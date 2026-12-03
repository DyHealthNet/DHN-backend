import heapq
import json
import timeit
import networkx as nx
import numpy as np
import pandas as pd
from django.apps import apps
from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.cache import cache
from django.http import JsonResponse, HttpResponseBadRequest
from rest_framework import generics
from drf_spectacular.utils import extend_schema_view

from network.models import UserContextLink, Context
from network.queries import *
from network.schemas.network_schemas import *
from network.whole_network import (
    _compute_node_degree_stats, parse_context_id, parse_query_params, parse_test_type,
)

import logging

logger = logging.getLogger('network')

######### Individual Nodes Network Queries ###########
@extend_schema_view(
    get=get_network_schema
)
class GetNetworkView(generics.GenericAPIView):
    @staticmethod
    def get(request):
        # Get request vars and test valid input
        request_load = read_in_network_request(request, get_node_type=True, get_limit=True, get_per_type=True,
                                               require_test_type=True)

        # retrieve nodes & edges from the flat schema (node_type/test_columns are no-ops here -
        # the new schema has no per-node-type tables or per-correction-method columns to select)
        start = timeit.default_timer()
        edges, nodes, externals, message = get_node_network_new(request_load["query_id"],
                                                thresh=request_load["significance_thresh"],
                                                limit=request_load["limit"], per_type=request_load["per_type"],
                                                test_type=request_load["test_type"])
        logger.debug(f"Retrieved nodes and edges in {timeit.default_timer() - start} seconds")

        # reformat Edges and Nodes and return as json
        result_edges = {}
        for table, results in edges.items():
            result_edges[table] = list(results)
        result_nodes = {}
        for results in nodes:
            # strip xrefs of db names -> currently not used
            # results["xrefs"] = strip_db_name(results["xrefs"])
            # group by source_table
            if results['source_table'] in result_nodes:
                result_nodes[results['source_table']].append(results)
            else:
                result_nodes[results['source_table']] = [results]
        # if edges is empty and nodes not the query went through but did not return any results
        logger.debug(f'result_edges: {result_edges}')
        logger.debug(f'all(not v for v in result_edges.values()): {all(not v for v in result_edges.values())}')
        logger.debug(f'result_nodes: {result_nodes}')
        logger.debug(f'nodes: {nodes}')
        if all(not v for v in result_edges.values()) and result_nodes:
            message = "No edges are found by the request"

        combined_query = {
            'Nodes': result_nodes,
            'Edges': result_edges,
            'External Edges': list(externals),
            'message': message
        }
        # logger.debug(f"Combined Query {combined_query}")
        return JsonResponse(combined_query, safe=False, status=200)


@extend_schema_view(
    get=get_network_context_schema
)
class GetNetworkContextView(LoginRequiredMixin, generics.GenericAPIView):
    @staticmethod
    def get(request):
        # Get request vars and test valid input
        request_load = read_in_network_request(request, get_node_type=True, get_limit=True, get_per_type=True,
                                               get_context_value=True)

        start = timeit.default_timer()
        try:
            edges, nodes, externals, message = get_node_network_new(
                request_load["query_id"],
                thresh=request_load["significance_thresh"],
                limit=request_load["limit"],
                per_type=request_load["per_type"],
                context_id=request_load["context_id"],
            )
        except ValueError as ex:
            return HttpResponseBadRequest(str(ex), status=405)
        logger.debug(f"Retrieved nodes and edges in {timeit.default_timer() - start} seconds")
        # reformat Edges and Nodes and return as json
        result_edges = {}
        for table, results in edges.items():
            result_edges[table] = list(results)
        result_nodes = {}
        for results in nodes:
            # strip xrefs of db names -> currently not used
            # results["xrefs"] = strip_db_name(results["xrefs"])
            # group by source_table
            if results['source_table'] in result_nodes:
                result_nodes[results['source_table']].append(results)
            else:
                result_nodes[results['source_table']] = [results]
        # if edges is empty and nodes not the query went through but did not return any results
        if all(not v for v in result_edges.values()) and result_nodes:
            message = "No edges are found by the request"

        combined_query = {
            'Nodes': result_nodes,
            'Edges': result_edges,
            'External Edges': list(externals),
            'message': message
        }
        #logger.debug(f"Combined Query {combined_query}")
        return JsonResponse(combined_query, safe=False, status=200)


######### Group of Nodes Network Queries ###########
@extend_schema_view(
   get=get_group_network_schema
)
class GetGroupNetworkView(generics.GenericAPIView):
    @staticmethod
    def get(request):
        # Get request vars and test valid input
        request_load = read_in_network_request(request, query_indiv_node=False, get_spanning_tree=True,
                                               require_test_type=True)

        # retrieve nodes & edges from the flat schema (no limit here - the old call for this
        # view never had one either; test_columns is a no-op, see GetNetworkView)
        start = timeit.default_timer()
        edges, nodes, externals = get_group_network_new(request_load["query_ids"],
                                                         thresh=request_load["significance_thresh"], limit=None,
                                                         test_type=request_load["test_type"])
        logger.debug(f"Retrieved nodes and edges in {timeit.default_timer() - start} seconds")
        # reformat Edges and Nodes and return as json
        result_edges = {}
        for table, results in edges.items():
            result_edges[table] = list(results)
        result_nodes = {}
        for results in nodes:
            # strip xrefs of db names -> currently not used
            # results["xrefs"] = strip_db_name(results["xrefs"])
            # group by source_table
            if results['source_table'] in result_nodes:
                result_nodes[results['source_table']].append(results)
            else:
                result_nodes[results['source_table']] = [results]

        message = ""
        if request_load["spanning_tree"] == "true":
            result_edges, message = calculate_minium_spanning_tree(result_nodes=result_nodes, result_edges=result_edges)
        else:
            # if edges is empty and nodes not the query went through but did not return any results
            if all(not v for v in result_edges.values()) and result_nodes:
                message = "No edges are found by the request"

        combined_query = {
            'Nodes': result_nodes,
            'Edges': result_edges,
            'External Edges': list(externals),
            'message': message,
        }
        #logger.debug(f"Combined Query {combined_query}")
        return JsonResponse(combined_query, safe=False, status=200)


@extend_schema_view(
   get=get_group_network_context_schema
)
class GetGroupNetworkContextView(LoginRequiredMixin, generics.GenericAPIView):
    @staticmethod
    def get(request):
        request_load = read_in_network_request(request, query_indiv_node=False,
                                               get_context_value=True, get_spanning_tree=True)
        start = timeit.default_timer()
        try:
            edges, nodes, externals = get_group_network_new(
                request_load["query_ids"],
                thresh=request_load["significance_thresh"],
                limit=None,
                context_id=request_load["context_id"],
            )
        except ValueError as ex:
            return HttpResponseBadRequest(str(ex), status=405)
        logger.debug(f"Retrieved nodes and edges in {timeit.default_timer() - start} seconds")
        # reformat Edges and Nodes and return as json
        result_edges = {}
        for table, results in edges.items():
            result_edges[table] = list(results)
        result_nodes = {}
        for results in nodes:
            # strip xrefs of db names -> currently not used
            # results["xrefs"] = strip_db_name(results["xrefs"])
            # group by source_table
            if results['source_table'] in result_nodes:
                result_nodes[results['source_table']].append(results)
            else:
                result_nodes[results['source_table']] = [results]

        message = ""
        if request_load["spanning_tree"] == "true":
            result_edges, message = calculate_minium_spanning_tree(result_nodes=result_nodes, result_edges=result_edges)
        else:
            # if edges is empty and nodes not the query went through but did not return any results
            if all(not v for v in result_edges.values()) and result_nodes:
                message = "No edges are found by the request"

        combined_query = {
            'Nodes': result_nodes,
            'Edges': result_edges,
            'External Edges': list(externals),
            'message': message,
        }
        #logger.debug(f"Combined Query {combined_query}")
        return JsonResponse(combined_query, safe=False, status=200)


######### External Nodes Network Queries ###########

# TODO make this compatible for external nodes as input (use and set parameter cohort_node=False in external_query())
@extend_schema_view(
    get=all_externals_schema
)
class GetAllExternalsView(generics.GenericAPIView):
    @staticmethod
    def get(request):
        # Get request var and test valid input
        query_id = request.GET.get("q")
        if query_id is None or query_id == "":
            return HttpResponseBadRequest('Query id q must be declared and non empty.', status=405)
        # retrieve external edges and their chris nodes (if available) or external nodes using queries/external_query
        # function
        externals, cohort_nodes, external_nodes = external_query(query_id)
        # reformat CHRIS and External Nodes and return as json
        nodes = {}
        for results in cohort_nodes:
            for result in results:
                # Strip db name from xrefs (everything until first dot) if xrefs a key of the node -> currently not used
                # if "xrefs" in result:
                #    result["xrefs"] = strip_db_name(result["xrefs"])
                # group by source_table
                if result['source_table'] in nodes:
                    nodes[result['source_table']].append(result)
                else:
                    nodes[result['source_table']] = [result]
        external_nodes = {}
        for results in external_nodes:
            for result in results:
                if "xrefs" in result:
                    # Strip db name from xrefs (everything until first dot) if xrefs a key of the node ->
                    # currently not used
                    # result["xrefs"] = strip_db_name("|".join(result["xrefs"]))
                    result["xrefs"] = "|".join(result["xrefs"])
                # group by source_table
                if result['source_table'] in external_nodes:
                    external_nodes[result['source_table']].append(result)
                else:
                    external_nodes[result['source_table']] = [result]
        combined_query = {
            'External Edges': list(externals),
            'Chris Nodes': nodes,
            'External Nodes': external_nodes
        }
        return JsonResponse(combined_query, safe=False, status=200)


######### Typeahead Query ###########

@extend_schema_view(
    get=typeahead_schema
)
class TypeaheadView(generics.GenericAPIView):
    @staticmethod
    def get(request):
        # Get request var and test valid input
        s = request.GET.get("s")
        context_value = request.GET.get("c")

        if s is None or s == "":
            return HttpResponseBadRequest('Query string s must be declared and non empty.', status=405)

        if context_value is not None and context_value != "" and context_value != "null":
            if not request.user.is_authenticated:
                print(f"context_value: {context_value}")
                return JsonResponse({'status': 'error', 'message': 'Search failed. User not authenticated and '
                                                                   'cannot inneract with a context'},
                                    status=400)  # 401?
            try:
                user_context = UserContextLink.objects.get(user_id=request.user.id, context_value=context_value)
                context_id = user_context.context_id
                context = Context.objects.get(context_id=int(context_id))
                context_variable_layers = context.params.get('variablesLayers')
                logger.debug(f"variable layers: {context_variable_layers}")
                # node_group values match layer names directly in the flat schema (no
                # cohort_* table-name translation needed, unlike layers_to_source_table).
                # Only an approximation (fully-selected layers, not leftover individual
                # variables) - fine as a short-lived fallback while the context is still
                # pending and the precise node set (below) isn't available yet.
                groups = context_variable_layers
                try:
                    # ground-truth node set actually part of the context's calculated
                    # network (already reflects layers/subLayers/variables, since it's
                    # derived straight from the context's own edge table) - narrows the
                    # `groups`-only filter above, which knows nothing of subLayers/variables
                    node_ids = get_context_node_ids(context_id)
                except ValueError as ex:
                    # context calculation hasn't produced its edge table yet (e.g. still
                    # pending) - fall back to the coarser layers-only filter
                    logger.debug(f"Could not resolve context node ids for typeahead: {ex}")
                    node_ids = None
            except UserContextLink.DoesNotExist:
                return HttpResponseBadRequest('Context not found.', status=404)
        else:
            groups = None
            node_ids = None

        # retrieve recommendations using the queries/typeahead_query function
        res = typeahead_query(s, groups, node_ids)
        # reformat and return as json
        dict_from_queryset = {item['id']: {'display_name': item['display_name'], 'description': item['description'],
                                           'source_table': item['source_table'], 'x_refs': item['xrefs'],
                                           'data_type': item['data_type']} for item in
                              res}
        return JsonResponse(dict_from_queryset, safe=True, status=200)


############# Helper Function ###############


def parse_json_param(request, param_name, default=None):
    """Helper function to safely parse JSON parameters from GET request."""
    value = request.GET.get(param_name, default)
    if value is None:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        logger.error(f"Failed to decode JSON for parameter: {param_name}")
        return HttpResponseBadRequest(f"Invalid JSON format for '{param_name}'", status=405)


def read_in_network_request(request, query_indiv_node=True, get_node_type=False, get_limit=False, get_per_type=False,
                            get_context_value=False, get_spanning_tree=False, require_test_type=False):
    """Extracts and validates network request parameters."""
    response_data = {}

    # Get query id(s)
    if query_indiv_node:
        query_id = request.GET.get("q")
        if query_id is None or query_id == "":
            return HttpResponseBadRequest('Query id q must be declared and non empty.', status=405)
        response_data["query_id"] = query_id
    else:
        query_ids = parse_json_param(request, "q", default=[])
        if isinstance(query_ids, HttpResponseBadRequest):
            return query_ids
        if query_ids is None or query_ids == "":
            return HttpResponseBadRequest('Query ids q must be a list of node ids and non empty.', status=405)
        response_data["query_ids"] = set(query_ids)

    # Get significance threshold #TODO test if None
    response_data["significance_thresh"] = request.GET.get("s")

    # Get Test configurations
    selected_options = parse_json_param(request, "o", default=None)
    if isinstance(selected_options, HttpResponseBadRequest):
        return selected_options
    try:
        test_columns = {
            f'{selected_options["contCont"]["value"]}_p_{selected_options["multTest"]["value"]}',
            f'{selected_options["catContB"]["value"]}_p_{selected_options["multTest"]["value"]}',
            f'{selected_options["catContM"]["value"]}_p_{selected_options["multTest"]["value"]}',
            f'{selected_options["catCat"]["value"]}_p_{selected_options["multTest"]["value"]}',
        }
    except (KeyError, TypeError):
        test_columns = set()
    response_data["test_columns"] = test_columns
    # New format: {testType: 'parametric'|'nonparametric', correction: 'bh'|'by'}
    test_type = selected_options.get("testType") if isinstance(selected_options, dict) else None
    if require_test_type:
        if test_type not in ('parametric', 'nonparametric'):
            return HttpResponseBadRequest(
                "Parameter 'o' must include testType: 'parametric' or 'nonparametric'.", status=405
            )
    response_data["test_type"] = test_type

    # Optional parameters
    # Get Node Type
    if get_node_type:
        response_data["node_type"] = request.GET.get("t")
    # Get Limit for node count retrival
    if get_limit:
        limit = request.GET.get("l")
        # limit can be set to None if request is based on significance filtering instead of Node count
        if limit == "" or limit is None:
            limit = None
        else:
            try:
                limit = int(limit)
                if limit > 50:
                    return HttpResponseBadRequest(f"Limit 'l' can be at most 50, not {limit}", status=405)
            except ValueError:
                return HttpResponseBadRequest(f"Limit 'l' must be an integer, not {limit}", status=405)
        response_data["limit"] = limit
    # Get option for node count retrival (per node type or overall)
    if get_per_type:
        per_type_str = request.GET.get("p")
        if per_type_str is None:
            return HttpResponseBadRequest('per type parameter must be declared and non empty.', status=405)
        if per_type_str.lower() not in ["true", "false"]:
            return HttpResponseBadRequest('per type parameter must be either true or false', status=405)
        per_type = per_type_str.lower() == "true"
        response_data["per_type"] = per_type  # Store as a proper boolean
    # Get context value -> context Id
    if get_context_value:
        context_value = request.GET.get("c")
        if context_value is not None and context_value != "" and context_value != "null":
            if not request.user.is_authenticated:
                print(f"context_value: {context_value}")
                return JsonResponse({'status': 'error', 'message': 'Permission denied. User not authenticated'},
                                    status=400)  # 401?
            try:
                user_context = UserContextLink.objects.get(user_id=request.user.id, context_value=context_value)
                context_id = user_context.context_id
            except UserContextLink.DoesNotExist:
                return HttpResponseBadRequest('Context not found.', status=404)
        else:
            return HttpResponseBadRequest('Context value not sent', status=405)
        response_data["context_id"] = context_id
    # Get spanning_tree option in case of group of nodes
    if get_spanning_tree:
        response_data["spanning_tree"] = request.GET.get("m")

    return response_data


def calculate_minium_spanning_tree(result_nodes, result_edges):
    message = ""
    # Create a graph
    graph = nx.Graph()

    # Add nodes to the graph
    for node_group in result_nodes:
        for node in result_nodes[node_group]:
            logger.debug(f"node {node}")
            graph.add_node(node['id'], description=node['description'], display_name=node['display_name'])

    logger.debug(f"result_edges {result_edges}")
    # Add edges to the graph (use 'p_value' as the weight)
    edge_lookup = {}
    edge_group_lookup = {}
    filtered_edges = {}
    for edge_group in result_edges:
        logger.debug(f"edge_group {edge_group}")
        filtered_edges[edge_group] = []
        for edge in result_edges[edge_group]:
            node_1 = edge.get('source')
            node_2 = edge.get('target')
            if node_1 is not None and node_2 is not None:
                edge_key = tuple(sorted([node_1, node_2]))
                edge_lookup[edge_key] = edge
                edge_group_lookup[edge_key] = edge_group
                weight = edge['p_value']  # Using p_value as the weight
                graph.add_edge(node_1, node_2, weight=weight)

    # Calculate the minimum spanning tree (MST)
    mst = nx.minimum_spanning_tree(graph)
    logger.debug(f"mst {mst}")

    # Prepare the filtered edges
    for u, v, weight in mst.edges(data=True):
        edge_key = tuple(sorted([u, v]))
        orig_edge = edge_lookup[edge_key]
        orig_edge_group = edge_group_lookup[edge_key]
        filtered_edges[orig_edge_group].append(orig_edge)
    if filtered_edges == result_edges:
        message = "No Minimal Spanning Tree found"
    return filtered_edges, message


######### Full Network Queries ###########
MAX_SIGNIFICANT_EDGES_RESULTS = 1000
MAX_SIGNIFICANT_NODES_RESULTS = 10000

# Only the standard significance threshold is cached -- other thresholds are rare/
# exploratory and would otherwise fill the cache with one-off entries that are never
# hit again. Cached forever (no timeout), like all_variables/variables_context_* in
# general.py: invalidated manually via `manage.py clear_cache` when scores are
# recomputed, and (for a specific context) by delete_context_tables() on context
# deletion.
FULL_NETWORK_STATS_CACHEABLE_THRESHOLD = 0.05


def _full_network_stats_cache_key(test_type, context_id):
    """
    A context's edge table already pins its own test_type, so context_id alone is a
    unique key there; the global (no context) case is keyed by test_type since both
    parametric and nonparametric are cached independently.
    """
    if context_id is not None:
        return f'full_network_stats_{context_id}'
    return f'full_network_stats_global_{test_type}'


def _rank_and_truncate_significant_network(candidate_links, max_edges=MAX_SIGNIFICANT_EDGES_RESULTS,
                                            max_nodes=MAX_SIGNIFICANT_NODES_RESULTS):
    """
    Ranks the significant network matching the user given threshold and parameter and truncates the
    Edges to MAX_SIGNIFICANT_EDGES_RESULTS and Nodes to MAX_SIGNIFICANT_NODES_RESULTS. Edges are ranked by p-value (ascending) and
    effect size (descending), with missing values sorting last. Nodes are ranked by their weighted
    degree (descending) and degree (descending), with missing values sorting last. The Weighted degree
    and degree of the returned nodes are computed over the entire significant network, not just the truncated edges.
    Meta information (total significant edges etc. is returned for displayed in the frontend.)

    candidate_links can run into the tens of millions for an unbounded whole-network fetch, where
    only the top max_edges/max_nodes are ever kept -- so ranking/degree computation here is done
    with vectorized numpy/pandas operations (factorize/bincount/lexsort) instead of a per-edge
    Python loop or heapq key-function call, either of which still costs O(n) Python-interpreter
    overhead even though almost all of that work gets thrown away. Verified equivalent to the
    previous per-edge/heapq implementation, tie-breaks included (see _edge_ranking_sort_key's git
    history for the reference semantics this mirrors). _compute_node_degree_stats stays Python-loop
    based for the much smaller bounded link lists used by the other network views, where that
    overhead doesn't matter.

    Returns (meta, node_stats_by_id, top_edges):
        - meta: total_significant_edges/nodes (true counts, pre-truncation),
          edges_truncated/nodes_truncated, max_edges/max_nodes.
        - node_stats_by_id: {node_id: {degree, weighted_degree, rank}} for the top nodes only.
        - top_edges: candidate_links truncated to max_edges, each with a 'rank' (1..N,
          global) attached.
    """
    total_significant_edges = len(candidate_links)
    sources = [edge['source'] for edge in candidate_links]
    targets = [edge['target'] for edge in candidate_links]
    p_arr = np.array([edge['p_value'] for edge in candidate_links], dtype=float)  # None -> nan
    effect_arr = np.array([edge['effect_size'] for edge in candidate_links], dtype=float)  # None -> nan

    # Integer-code every node touched by an edge (source+target) in one pass -- pandas'
    # factorize() uses a C hash table, dramatically faster at this size than either a
    # Python dict loop or np.unique's comparison sort over object-dtype strings.
    node_codes, all_nodes = pd.factorize(np.asarray(sources + targets, dtype=object))
    source_codes = node_codes[:total_significant_edges]
    target_codes = node_codes[total_significant_edges:]
    total_significant_nodes = len(all_nodes)

    # weight = -log10(p) * |effect size|, mirroring _compute_edge_weight/_compute_minus_log_p
    # (None p_value/effect_size -> nan here -> treated the same as their None case below).
    with np.errstate(divide='ignore', invalid='ignore'):
        p_safe = np.where(p_arr <= 0, np.finfo(float).tiny, p_arr)
        minus_log_p = -np.log10(p_safe)
    minus_log_p = np.where(np.isnan(p_arr), 0.0, minus_log_p)
    abs_effect = np.where(np.isnan(effect_arr), 0.0, np.abs(effect_arr))
    weight = minus_log_p * abs_effect

    degree_counts = (np.bincount(source_codes, minlength=total_significant_nodes)
                      + np.bincount(target_codes, minlength=total_significant_nodes))
    weighted_degree_sums = (np.bincount(source_codes, weights=weight, minlength=total_significant_nodes)
                             + np.bincount(target_codes, weights=weight, minlength=total_significant_nodes))

    # Top edges: p-value ascending, |effect size| descending, missing values sort last on
    # either key -- mirrors the frontend's rankEdges() (networkRanking.js) exactly, so the
    # globally top-ranked edges computed here match what the client would have picked.
    # np.lexsort sorts ascending by keys in last-to-first priority order (and is stable, so
    # ties keep candidate_links' original order, same as the previous sorted()/heapq
    # implementation) -- passing (effect_key, effect_missing, p_key, p_missing) reproduces the
    # same (p_missing, p_value, effect_missing, -|effect|) tuple comparison as before.
    p_missing = np.isnan(p_arr)
    effect_missing = np.isnan(effect_arr)
    p_sort_key = np.where(p_missing, 0.0, p_arr)
    effect_sort_key = np.where(effect_missing, 0.0, -np.abs(effect_arr))
    edge_order = np.lexsort((effect_sort_key, effect_missing, p_sort_key, p_missing))

    top_edges = []
    for rank, idx in enumerate(edge_order[:max_edges], start=1):
        edge = candidate_links[idx]
        edge['rank'] = rank
        top_edges.append(edge)

    # Top nodes: only total_significant_nodes candidates (a tiny fraction of
    # total_significant_edges), so a plain heapq.nsmallest is already fast here.
    ranked_node_indices = heapq.nsmallest(
        max_nodes,
        range(total_significant_nodes),
        key=lambda i: (-weighted_degree_sums[i], -degree_counts[i], all_nodes[i]),
    )
    node_stats_by_id = {
        all_nodes[i]: {
            'degree': int(degree_counts[i]),
            'weighted_degree': float(weighted_degree_sums[i]),
            'rank': rank,
        }
        for rank, i in enumerate(ranked_node_indices, start=1)
    }

    meta = {
        'total_significant_edges': total_significant_edges,
        'total_significant_nodes': total_significant_nodes,
        'edges_truncated': total_significant_edges > max_edges,
        'nodes_truncated': total_significant_nodes > max_nodes,
        'max_edges': max_edges,
        'max_nodes': max_nodes,
    }
    return meta, node_stats_by_id, top_edges


@extend_schema_view(get=get_full_network_schema)
class GetFullNetworkView(generics.GenericAPIView):
    @staticmethod
    def get(request):
        limit, threshold, per_node_limit, density = parse_query_params(request)

        # Handle error responses
        if isinstance(limit, HttpResponseBadRequest):
            return limit
        if isinstance(threshold, HttpResponseBadRequest):
            return threshold
        if isinstance(per_node_limit, HttpResponseBadRequest):
            return per_node_limit
        if isinstance(density, HttpResponseBadRequest):
            return density

        context_id = parse_context_id(request)
        if isinstance(context_id, HttpResponseBadRequest):
            return context_id

        # A context has its own fixed testType (Context.params['testType']) --
        # only require/parse the request's testType when no context is selected.
        if context_id is None:
            test_type = parse_test_type(request)
            if isinstance(test_type, HttpResponseBadRequest):
                return test_type
        else:
            try:
                _, test_type = resolve_context_edge_table(context_id)
            except ValueError as ex:
                return HttpResponseBadRequest(str(ex), status=405)

        # Explicit opt-in from the "Full Network Statistics" panel (see
        # buildWholeNetworkByPvalThreshUrl in data-network.vue) -- ranking/truncation
        # below is gated on this flag rather than inferred from which of
        # limit/per_node_limit/density happen to be absent, so a future caller can't
        # accidentally get the truncated ranking view (or the stats panel silently stop
        # truncating) just because it does/doesn't happen to pass some other param.
        full_network_stats = request.GET.get('full_network_stats') in ('1', 'true', 'True')
        if full_network_stats and threshold is None:
            return HttpResponseBadRequest('threshold is required when full_network_stats is set.', status=405)

        full_network_stats_cache_key = None
        if full_network_stats and threshold == FULL_NETWORK_STATS_CACHEABLE_THRESHOLD:
            full_network_stats_cache_key = _full_network_stats_cache_key(test_type, context_id)
            if not settings.NO_CACHE and full_network_stats_cache_key in cache:
                logger.info(f"Cache hit: {full_network_stats_cache_key}")
                return cache.get(full_network_stats_cache_key)

        logger.info(
            'Start full network request with limit=%s threshold=%s per_node_limit=%s density=%s '
            'full_network_stats=%s test_type=%s context_id=%s',
            limit,
            threshold,
            per_node_limit,
            density,
            full_network_stats,
            test_type,
            context_id,
        )

        # Extract candidate_links, selected_links, and nodes from the database
        candidate_links, selected_links, used_node_ids = get_whole_network(
            test_type=test_type,
            thresh=threshold,
            limit=limit,
            per_node_limit=per_node_limit,
            density=density,
            context_id=context_id,
        )

        # Only the explicit "Full Network Statistics" request (full_network_stats=true)
        # gets ranked and truncated: selected_links there is every edge matching threshold,
        # unsorted and unbounded, which doesn't scale to bigger cohorts -- rank and truncate
        # it (see _rank_and_truncate_significant_network) so the response stays bounded, and
        # restrict points to the top-ranked nodes instead of the whole cohort/context below.
        # Every other request -- including "Send Whole Network" building the graph itself,
        # even if it were ever called with threshold instead of density -- comes back
        # bounded (by density/limit/per_node_limit as given) and keeps its existing,
        # untruncated shape.
        ranking_meta = None
        node_stats_by_id = {}
        if full_network_stats:
            ranking_meta, node_stats_by_id, selected_links = _rank_and_truncate_significant_network(selected_links)

        response_links = selected_links

        # degree/weighted_degree for every node touched by the returned links -- the
        # ranking branch above already computed these (plus 'rank') for its top nodes;
        # otherwise (bounded "Send Whole Network"/search fetches) compute them fresh so
        # every point still carries degree/weighted_degree for e.g. rank-based coloring.
        degree_stats_by_id = node_stats_by_id if node_stats_by_id else _compute_node_degree_stats(response_links)

        node_model = apps.get_model('network', 'Nodes')
        if node_stats_by_id:
            cohort_nodes = node_model.objects.filter(node_id__in=node_stats_by_id.keys()).values(
                'node_id', 'display_name', 'node_group', 'node_subgroup', 'data_type', 'description', 'xrefs')
        else:
            cohort_nodes = node_model.objects.all().values('node_id', 'display_name', 'node_group', 'node_subgroup', 'data_type', 'description', 'xrefs')
            if context_id is not None:
                # Nodes/points are otherwise every row of the (context-independent) Nodes
                # table -- restrict to only the variables actually part of this context
                # (e.g. a protein-only context shouldn't surface phenotype/metabolite nodes).
                context_node_ids = get_context_node_ids(context_id)
                cohort_nodes = cohort_nodes.filter(node_id__in=context_node_ids)

        points = [
            {
                'id': node['node_id'],
                'label': node.get('display_name') or node['node_id'],
                'type': node.get('node_group') or '',
                'subtype': node.get('node_subgroup') or '',
                'source_table': node.get('node_group'),
                'data_type': node.get('data_type') or '',
                'description': node.get('description') or '',
                'xrefs': node.get('xrefs') or '',
                **degree_stats_by_id.get(node['node_id'], {}),
            }
            for node in cohort_nodes
            if node.get('node_id') and (not node_stats_by_id or node['node_id'] in node_stats_by_id)
        ]
        if node_stats_by_id:
            # The DB lookup above doesn't preserve order -- put points back in
            # weighted-degree rank order.
            points.sort(key=lambda point: point['rank'])

        logger.info(
            'Retrieval complete. points=%s links=%s candidates=%s',
            len(points),
            len(selected_links),
            len(candidate_links),
        )

        meta = {
            'point_count': len(points),
            'link_count': len(response_links),
            'candidate_link_count': len(candidate_links),
            'limit': limit,
            'threshold': threshold,
            'per_node_limit': per_node_limit,
            'test_type': test_type,
            'context_id': context_id,
            #'edge_weight': edge_weight,
        }
        if ranking_meta:
            meta.update(ranking_meta)

        response = JsonResponse(
            {
                'meta': meta,
                'points': points,
                'links': response_links,
            },
            status=200,
        )
        if full_network_stats_cache_key is not None and not settings.NO_CACHE:
            cache.set(full_network_stats_cache_key, response, timeout=None)
        return response
