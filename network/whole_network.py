"""
Helpers shared by the two whole-network views: GetFullNetworkView (network/views/network.py)
and GetCommunitiesView (network/views/community_detection.py).
"""
from collections import defaultdict

import numpy as np
from django.http import HttpResponseBadRequest

from network.models import UserContextLink


def parse_query_params(request):
    """
    Parse and validate query parameters for the full network and community detection views.
    
    Returns:
        tuple: (limit, threshold, per_node_limit) or HttpResponseBadRequest on error
    """
    def parse_param(value, param_type, param_name, min_val=None, max_val=None):
        """Helper to parse, convert, and validate individual parameters."""
        if value in ['', 'null', None]:
            return None
        
        try:
            converted = param_type(value)
        except (ValueError, TypeError):
            return HttpResponseBadRequest(f'{param_name} must be a {param_type.__name__}.', status=405)
        
        if min_val is not None and converted < min_val:
            return HttpResponseBadRequest(f'{param_name} must be > {min_val - 1}.', status=405)
        
        if max_val is not None and converted > max_val:
            # Special case: cap limit at max instead of error
            if param_name == 'limit':
                return max_val
            return HttpResponseBadRequest(f'{param_name} must be <= {max_val}.', status=405)
        
        return converted
    
    density = parse_param(request.GET.get('density'), float, 'density', min_val=0, max_val=1)
    if isinstance(density, HttpResponseBadRequest):
        return None, None, None, density
    
    limit = parse_param(request.GET.get('limit'), int, 'limit', min_val=1, max_val=20000)
    if isinstance(limit, HttpResponseBadRequest):
        return limit, None, None, None
    
    
    threshold = parse_param(request.GET.get('threshold'), float, 'threshold', min_val=0, max_val=1)
    if isinstance(threshold, HttpResponseBadRequest):
        return None, threshold, None, None
    
    per_node_limit = parse_param(request.GET.get('per_node_limit'), int, 'per_node_limit', min_val=1)
    if isinstance(per_node_limit, HttpResponseBadRequest):
        return None, None, per_node_limit, None
    
    # Ensure at least one parameter is provided
    if limit is None and threshold is None and per_node_limit is None and density is None:
        return HttpResponseBadRequest('At least one of limit, threshold, per_node_limit or density must be provided.', status=405), None, None, None

    return limit, threshold, per_node_limit, density


def parse_test_type(request):
    test_type = (request.GET.get('testType') or '').strip().lower()
    if test_type not in ('parametric', 'nonparametric'):
        return HttpResponseBadRequest(
            "testType must be 'parametric' or 'nonparametric'.",
            status=405,
        )
    return test_type


def parse_context_id(request):
    """
    Resolve the optional 'c' (context value) query param to a context_id for the
    requesting user, mirroring read_in_network_request()'s context resolution
    (network/views/network.py). Returns None when no context is selected --
    the full network and community detection views then run against the global edges_parametric/nonparametric
    tables as before.
    """
    context_value = request.GET.get('c')
    if context_value in ('', 'null', None):
        return None
    if not request.user.is_authenticated:
        return HttpResponseBadRequest('Permission denied. User not authenticated.', status=400)
    try:
        user_context = UserContextLink.objects.get(user_id=request.user.id, context_value=context_value)
    except UserContextLink.DoesNotExist:
        return HttpResponseBadRequest('Context not found.', status=404)
    return user_context.context_id


def _compute_minus_log_p(p_value):
    """-log10(p), clamped so p<=0 stays a large finite number instead of 0/inf."""
    if p_value is None:
        return 0.0
    if p_value <= 0:
        p_value = np.finfo(float).tiny
    return -np.log10(p_value)


def _compute_edge_weight(edge):
    """Mirrors community_detection_benchmark's '-logp_e_abs_raw' mode: -log10(p) * |effect size|."""
    minus_log_p = _compute_minus_log_p(edge.get('p_value'))
    effect_size = edge.get('effect_size')
    abs_e_value = abs(effect_size) if effect_size is not None else 0.0
    return minus_log_p * abs_e_value


def _compute_node_degree_stats(links):
    """
    {node_id: {'degree': int, 'weighted_degree': float}} for every node touched by links,
    where weighted_degree sums _compute_edge_weight over each node's incident edges.
    """
    degree = defaultdict(int)
    weighted_degree = defaultdict(float)
    for edge in links:
        weight = _compute_edge_weight(edge)
        for node_id in (edge['source'], edge['target']):
            degree[node_id] += 1
            weighted_degree[node_id] += weight
    return {
        node_id: {'degree': degree[node_id], 'weighted_degree': weighted_degree[node_id]}
        for node_id in degree
    }
