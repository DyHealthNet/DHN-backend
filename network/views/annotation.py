import logging

from celery.result import AsyncResult
from django.http import HttpResponseBadRequest, JsonResponse
from rest_framework import generics
from drf_spectacular.utils import extend_schema_view

from network.gemini import GeminiCallError, _build_prompt, _call_gemini, _require_gemini_configured
from network.queries import query_node_annotation_details
from network.schemas.annotation_schemas import (
    annotate_node_set_schema, community_annotation_status_schema, run_community_annotation_schema,
)
from network.tasks import run_community_annotation_task

logger = logging.getLogger('network')


@extend_schema_view(post=run_community_annotation_schema)
class RunCommunityAnnotationView(generics.GenericAPIView):
    """
    Kicks off the Community Annotation batch job (g:Profiler + Reactome + Gemini for every
    community) as a background Celery task -- this can take several minutes, so it's dispatched
    rather than run inline. See CommunityAnnotationStatusView for polling and
    network.tasks.run_community_annotation_task for the actual work. Not login-restricted --
    nothing here is persisted per-user; results only ever live in the Celery result backend keyed
    by runId, same as the unrestricted AnnotateNodeSetView.
    """

    def post(self, request, *args, **kwargs):
        communities = request.data.get('communities')
        if not isinstance(communities, dict) or not communities:
            return HttpResponseBadRequest(
                "communities must be a non-empty object of community_id -> [node_id, ...]."
            )
        resolution = request.data.get('resolution')

        has_node_ids = any(isinstance(node_ids, list) and node_ids for node_ids in communities.values())
        if not has_node_ids:
            return HttpResponseBadRequest("communities must contain at least one node ID.")

        # Fail fast on a missing API key rather than spending minutes on g:Profiler/Reactome
        # calls only to be unable to produce labels at the end.
        not_configured = _require_gemini_configured()
        if not_configured is not None:
            return not_configured

        task = run_community_annotation_task.delay(communities, resolution)
        logger.info(
            "Community annotation run started: %s (%d communities)", task.id, len(communities),
        )
        return JsonResponse({'status': 'success', 'runId': task.id}, status=200)


@extend_schema_view(get=community_annotation_status_schema)
class CommunityAnnotationStatusView(generics.GenericAPIView):
    @staticmethod
    def get(request):
        run_id = request.GET.get('runId')
        if not run_id:
            return HttpResponseBadRequest('No runId provided.', status=400)

        task = AsyncResult(run_id)
        if task.status == 'FAILURE':
            # task.traceback is the formatted traceback string Celery stores separately from
            # the exception itself -- str(task.result) alone only gives the exception's message
            # (e.g. "cannot access local variable 'x'..."), not where it happened.
            logger.error("Community annotation run %s failed:\n%s", run_id, task.traceback)
            return JsonResponse(
                {'status': task.status, 'result': str(task.result), 'traceback': task.traceback}, status=200
            )
        if task.status == 'SUCCESS':
            # run_community_annotation_task wraps its per-community results together with
            # reactome_failed/gprofiler_failed flags (each external API's failure is silently
            # tolerated per-community -- see network.enrichment.run_reactome_analysis and
            # run_gprofiler_multi_query -- so this is the only place those signals surface);
            # unwrapped here so `result` keeps the flat community_id -> {...} shape the
            # frontend already expects.
            return JsonResponse({
                'status': task.status,
                'result': task.result.get('communities', {}),
                'reactomeFailed': task.result.get('reactome_failed', False),
                'gprofilerFailed': task.result.get('gprofiler_failed', False),
            })
        return JsonResponse({'status': task.status, 'result': task.result})


@extend_schema_view(post=annotate_node_set_schema)
class AnnotateNodeSetView(generics.GenericAPIView):
    @staticmethod
    def post(request):
        # Use DRF's already-parsed request.data rather than request.body: on a DRF
        # Request object the underlying stream may already be consumed by the time the
        # view runs, which makes .body raise RawPostDataException.
        node_ids = request.data.get('node_ids')
        if not isinstance(node_ids, list) or not node_ids:
            return HttpResponseBadRequest("node_ids must be a non-empty list of node IDs.")

        not_configured = _require_gemini_configured()
        if not_configured is not None:
            return not_configured

        node_details = query_node_annotation_details(node_ids)
        if not node_details:
            return HttpResponseBadRequest("None of the provided node_ids were found.")

        prompt = _build_prompt(node_details)
        logger.info("Requesting Gemini label for %d node(s)", len(node_details))

        try:
            label_data = _call_gemini(prompt)
        except GeminiCallError:
            return JsonResponse({"error": "Could not get a label from Gemini. Please try again."}, status=502)

        return JsonResponse({
            "label": label_data.get("label", ""),
            "rationale": label_data.get("rationale", ""),
        })
