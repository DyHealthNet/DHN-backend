import json
import logging

import requests
from django.conf import settings
from django.http import JsonResponse

logger = logging.getLogger('network')

# Tried in order; only falls through to the next entry when THIS model specifically is
# unusable -- 404 (retired/no longer available, as gemini-2.5-flash already is for new
# users), 429 (rate-limited/quota), 503 (overloaded), or a read timeout -- see
# _call_gemini. Avoids preview-tagged models where possible (they can be retired abruptly),
# though the final fallback may still be a preview model as a last resort.
GEMINI_MODEL_FALLBACKS = ['gemini-3.6-flash', 'gemini-3.5-flash', 'gemini-3.1-flash-lite', 'gemini-3-flash-preview']
GEMINI_TIMEOUT_SECONDS = 30
# Bulk community-labeling prompts are much larger (many communities' worth of nodes in
# one request) and take Gemini noticeably longer to generate than a single-node prompt.
GEMINI_BULK_TIMEOUT_SECONDS = 90
# Status codes that mean "this specific model is unusable right now" rather than "the
# request itself is wrong" -- worth trying the next model in the list rather than failing.
GEMINI_FALLBACK_STATUS_CODES = (404, 429, 503)


class GeminiCallError(Exception):
    """Raised when a Gemini request fails or returns an unparseable response."""


def _require_gemini_configured():
    """Returns a 502 JsonResponse if GEMINI_API_KEY is missing, else None."""
    if not settings.GEMINI_API_KEY:
        logger.error("Gemini view called but GEMINI_API_KEY is not configured.")
        return JsonResponse(
            {"error": "Gemini labeling is not configured on this server (missing GEMINI_API_KEY)."},
            status=502,
        )
    return None


def _gemini_endpoint(model):
    return f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'


def _call_gemini(prompt, timeout=GEMINI_TIMEOUT_SECONDS, models=GEMINI_MODEL_FALLBACKS):
    """
    POSTs prompt to Gemini, trying each model in `models` in order. Falls through to the
    next model only when this specific model is unusable (404 retired/not found, 429
    rate-limited/quota, 503 overloaded, or a read timeout) -- any other failure (bad key,
    malformed response) raises immediately, since retrying it against a different model
    wouldn't fix it and would only add latency. Returns the parsed JSON response dict.
    Raises GeminiCallError if every model fails.
    """
    for i, model in enumerate(models):
        has_next_model = i < len(models) - 1
        try:
            response = requests.post(
                _gemini_endpoint(model),
                params={"key": settings.GEMINI_API_KEY},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"response_mime_type": "application/json"},
                },
                timeout=timeout,
            )
            if response.status_code in GEMINI_FALLBACK_STATUS_CODES and has_next_model:
                logger.warning(
                    "Gemini model %s returned %d (unusable), falling back to %s",
                    model, response.status_code, models[i + 1],
                )
                continue
            response.raise_for_status()
            payload = response.json()
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        except requests.Timeout as ex:
            if has_next_model:
                logger.warning("Gemini model %s timed out, falling back to %s", model, models[i + 1])
                continue
            logger.error("Gemini request failed: %s | response body: (timeout, no response)", ex)
            raise GeminiCallError(str(ex)) from ex
        except (requests.RequestException, KeyError, IndexError, ValueError) as ex:
            # Gemini's error body (esp. for 429s) names the specific quota that was hit
            # and its limit -- raise_for_status() discards it, so log it explicitly.
            error_body = ex.response.text if isinstance(ex, requests.HTTPError) and ex.response is not None else ""
            logger.error("Gemini request failed: %s | response body: %s", ex, error_body)
            raise GeminiCallError(str(ex)) from ex


def _format_node_line(node):
    line = (
        f"- {node.get('display_name') or node.get('node_id')} "
        f"(group: {node.get('node_group') or 'unknown'}, "
        f"subgroup: {node.get('node_subgroup') or 'none'}): "
        f"{node.get('description') or 'no description available'}"
    )
    xrefs = node.get('xrefs')
    if xrefs:
        line += f" [xrefs: {xrefs}]"
    return line


def _build_prompt(node_details):
    lines = [
        "You are helping annotate a community/cluster of nodes from a multi-omics heterogenous association network. "
        "Each node is a gene, phenotype, protein, or metabolite or similar omics variable while the edges upon which "
        "the clustering was performed represent associations between them. Given the nodes below, propose ONE short "
        "label (a single concise phrase, not a list) capturing the community's overall shared theme, and a "
        "one-sentence rationale. Synthesize a single overarching theme even if the nodes span several biological "
        "categories or subgroups -- do not enumerate multiple sub-themes or list the distinct subgroups separately "
        "in the label. If the nodes truly share no coherent theme at all, say so plainly in one short phrase (e.g. "
        "\"No clear shared theme\") rather than listing what the different subsets are about.",
        "",
        "Nodes:",
    ]
    lines.extend(_format_node_line(node) for node in node_details)
    lines.append("")
    lines.append('Respond with a JSON object of the form {"label": "...", "rationale": "..."}.')
    return "\n".join(lines)


def _format_enrichment_lines(gprofiler_terms, reactome_pathways, top_n=5):
    """
    Renders a community's top gProfiler terms / Reactome pathways as prompt lines (names only,
    keeps the prompt bounded even with many communities). Returns [] if neither is available,
    so the caller can fall back to the plain node-list format.
    """
    lines = []
    if gprofiler_terms:
        names = ', '.join(term['name'] for term in gprofiler_terms[:top_n])
        lines.append(f"Top enriched terms (g:Profiler): {names}")
    if reactome_pathways:
        names = ', '.join(pathway['name'] for pathway in reactome_pathways[:top_n])
        lines.append(f"Top enriched pathways (Reactome): {names}")
    return lines


def _build_multi_community_prompt_with_enrichment(communities_details, communities_gprofiler, communities_reactome):
    """
    Builds the labeling prompt for all communities at once. Gives each community its top
    g:Profiler terms and Reactome pathways (from network.enrichment.run_gprofiler_multi_query /
    run_reactome_analysis) as grounding evidence, so the label/rationale reflects actual
    pathway enrichment rather than only node names/descriptions. communities_details is
    {community_id: [node_detail_dict, ...]}; communities_gprofiler and communities_reactome are
    {community_id: [...]} -- a community missing from either (or with an empty list) just gets
    the plain node-list format for that part.
    """
    lines = [
        "You are helping annotate the communities/clusters produced by running community detection on a "
        "multi-omics heterogenous association network. Each node is a gene, phenotype, "
        "protein, metabolite, or similar omics variable; edges represent associations between them. Below are "
        "ALL communities from this resolution at once, each with its member nodes and, where available, the "
        "results of functional enrichment analysis (g:Profiler) and pathway over-representation analysis "
        "(Reactome) run on that community's proteins/metabolites. For EACH community, propose ONE short label "
        "(a single concise phrase, not a list) and a one-sentence rationale. When enrichment results are given "
        "for a community, ground the label and rationale in that evidence rather than guessing from node names "
        "alone. Synthesize a single overarching theme per community even when it spans several biological "
        "categories or subgroups -- do not enumerate multiple sub-themes or list the distinct subgroups "
        "separately within one community's label. If a community truly has no coherent theme at all (and no "
        "supporting enrichment), say so plainly in one short phrase. Since you can see every community "
        "together, also make the labels mutually distinctive across communities -- avoid giving two different "
        "communities the same or a near-identical label unless their node sets are genuinely indistinguishable.",
        "",
    ]
    for community_id, node_details in communities_details.items():
        lines.append(f"Community {community_id} ({len(node_details)} nodes):")
        lines.extend(_format_enrichment_lines(
            communities_gprofiler.get(community_id), communities_reactome.get(community_id),
        ))
        lines.extend(_format_node_line(node) for node in node_details)
        lines.append("")
    community_ids = ", ".join(f'"{cid}"' for cid in communities_details.keys())
    lines.append(
        "Respond with a JSON object of the form "
        '{"communities": {"<community_id>": {"label": "...", "rationale": "..."}, ...}}, '
        f"using exactly these community id keys: {community_ids}."
    )
    return "\n".join(lines)
