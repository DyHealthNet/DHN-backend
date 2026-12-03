from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiResponse

from network.schemas.shared_parameters import NOT_LOGGED_IN_RESPONSE, WHOLE_NETWORK_PARAMETERS, WHOLE_NETWORK_RESPONSES

# q/o are JSON encoded strings on the group/test options parameters -- declared as STR so that
# Swagger sends them as written instead of expanding an object into separate query parameters.
TEST_OPTIONS_EXAMPLE = '{"testType": "parametric", "correction": "bh"}'

NODE_QUERY_PARAMETER = OpenApiParameter(
    name='q',
    description='query id/ node id',
    required=True,
    type=OpenApiTypes.STR,
    location=OpenApiParameter.QUERY,
)
NODE_LIST_QUERY_PARAMETER = OpenApiParameter(
    name='q',
    description='query ids as a JSON encoded list, e.g. ["node1", "node2"]',
    required=True,
    type=OpenApiTypes.STR,
    location=OpenApiParameter.QUERY,
)
NODE_TYPE_PARAMETER = OpenApiParameter(
    name='t',
    description='query type/ node type. Accepted, but not used by the current backend.',
    required=False,
    type=OpenApiTypes.STR,
    location=OpenApiParameter.QUERY,
)
LIMIT_PARAMETER = OpenApiParameter(
    name='l',
    description='Maximum number of neighbouring nodes, at most 50. Empty or omitted returns all of them.',
    required=False,
    type=OpenApiTypes.INT,
    location=OpenApiParameter.QUERY,
)
PER_TYPE_PARAMETER = OpenApiParameter(
    name='p',
    description='true applies the limit l separately per node type, false applies it overall',
    required=True,
    type=OpenApiTypes.BOOL,
    location=OpenApiParameter.QUERY,
)
THRESHOLD_PARAMETER = OpenApiParameter(
    name='s',
    description='Significance threshold on the p-value. Omitted means no significance filtering.',
    required=False,
    type=OpenApiTypes.FLOAT,
    location=OpenApiParameter.QUERY,
)
TEST_OPTIONS_PARAMETER = OpenApiParameter(
    name='o',
    description='JSON encoded test options. testType must be parametric or nonparametric; correction '
                f'is accepted but not used. e.g. {TEST_OPTIONS_EXAMPLE}',
    required=True,
    type=OpenApiTypes.STR,
    location=OpenApiParameter.QUERY,
)
CONTEXT_TEST_OPTIONS_PARAMETER = OpenApiParameter(
    name='o',
    description="Accepted, but not used: a context always uses its own testType",
    required=False,
    type=OpenApiTypes.STR,
    location=OpenApiParameter.QUERY,
)
SPANNING_TREE_PARAMETER = OpenApiParameter(
    name='m',
    description='true requests a minimal spanning tree between the nodes; false or omitted returns the '
                'significant edges connecting them',
    required=False,
    type=OpenApiTypes.BOOL,
    location=OpenApiParameter.QUERY,
)
CONTEXT_PARAMETER = OpenApiParameter(
    name='c',
    description='The value of the context which specifies at which tab it is supposed to be shown '
                'specific for the authenticated user.',
    required=True,
    type=OpenApiTypes.STR,
    location=OpenApiParameter.QUERY,
)
CSRF_COOKIE_PARAMETER = OpenApiParameter(
    name='csrftoken',
    description='The CSRF token provided in the request header.',
    required=False,
    type=OpenApiTypes.STR,
    location=OpenApiParameter.COOKIE,
)
SESSION_COOKIE_PARAMETER = OpenApiParameter(
    name="sessionid",
    location=OpenApiParameter.COOKIE,
    required=True,
    description="Session cookie for authentication.",
    type=OpenApiTypes.STR,
)
CONTEXT_NOT_FOUND_RESPONSE = OpenApiResponse(
    description="Context not found",
    examples={
        "application/json": {
            "status": "error",
            "message": "Context not found"
        }
    }
)

typeahead_schema = extend_schema(
        summary="Returns node id/name recommendations depending on the input request typed by the user",
        description="""Returns a dictionary of node ids in JSON format containing a display name, description, and
        source_table (/node_type) (as dictionary) depending on the input request typed by the user which is sent via
         (sub)string s. If a context value c is sent, the recommendations are restricted to that context, which
         requires that a user is logged in.
            """,
        parameters=[
            OpenApiParameter(
                name='s',
                description='typed query string',
                required=True,
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
            ),
            OpenApiParameter(
                name='c',
                description='Context value to restrict the recommendations to',
                required=False,
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
            ),
        ],
        responses={
            200: OpenApiResponse(
                description="Successfully retrieved node recommendations",
            ),
            400: OpenApiResponse(
                description="A context was requested without being logged in",
                examples={
                    "application/json": {
                        'status': 'error',
                        'message': 'Search failed. User not authenticated and '
                                     'cannot inneract with a context'
                    }
                }
            ),
            404: CONTEXT_NOT_FOUND_RESPONSE,
            405: OpenApiResponse(
                description="Query string s was not provided",
            ),
        }
    )

all_externals_schema = extend_schema(
        summary="Returns all external edges and their nodes for a query node q",
        description="""Returns all external edges and their nodes for a query node q in JSON format. Maps external edges
            where the partner node exists as a chris node back otherwise returns external node.
            e.g. input: q="x0rd09"
            """,
        parameters=[NODE_QUERY_PARAMETER],
        responses={
            200: OpenApiResponse(
                description="Successfully retrieved external nodes",
            ),
            405: OpenApiResponse(
                description="Query id q was not provided",
            ),
        }
    )

get_network_schema = extend_schema(
        summary="Returns the top or all significant network edges and corresponding nodes that are connected to a "
                "query node q",
        description=f"""Returns for a query node q the significant network edges and corresponding nodes in JSON
            format: the top l (limit) if l is set, separately for each node type if p is true (e.g. for limit 10 and
            three node types -> 30 edges), otherwise all of them. Significance is determined by the significance
            threshold s and the test type given with o.
            e.g. input: q="x0rd09", l="3", p="false", s="0.05", o='{TEST_OPTIONS_EXAMPLE}'
            """,
        parameters=[
            NODE_QUERY_PARAMETER,
            NODE_TYPE_PARAMETER,
            LIMIT_PARAMETER,
            PER_TYPE_PARAMETER,
            THRESHOLD_PARAMETER,
            TEST_OPTIONS_PARAMETER,
        ],
        responses={
            200: OpenApiResponse(
                description="Successfully retrieved nodes and edges",
            ),
            405: OpenApiResponse(
                description=(
                    "Request was not processed due to one of the following reasons:\n"
                    "1. query node q or per type variable p was not provided.\n"
                    "2. o is not valid JSON or has no valid testType.\n"
                    "3. l is not an integer or > 50, or p is neither true or false. "
                ),
            )
        }
    )

get_network_context_schema = extend_schema(
        summary="Returns the top or all significant network edges and corresponding nodes that are connected to a "
                "query node q for a given context",
        description="""Returns for a query node q the significant network edges and corresponding nodes in JSON
            format: the top l (limit) if l is set, separately for each node type if p is true (e.g. for limit 10 and
            three node types -> 30 edges), otherwise all of them. Significance is determined by the significance
            threshold s.
            The query is restricted to the currently selected context of the user which is derived from the users id,
            which requires that a user is logged in (otherwise the request fails) and the context value c of the
            selected context.
            e.g. input: q="x0rd09", l="3", p="false", s="0.05", c="3"
            """,
        parameters=[
            CSRF_COOKIE_PARAMETER,
            SESSION_COOKIE_PARAMETER,
            CONTEXT_PARAMETER,
            NODE_QUERY_PARAMETER,
            NODE_TYPE_PARAMETER,
            LIMIT_PARAMETER,
            PER_TYPE_PARAMETER,
            THRESHOLD_PARAMETER,
            CONTEXT_TEST_OPTIONS_PARAMETER,
        ],
        responses={
            200: OpenApiResponse(
                description="Successfully retrieved nodes and edges",
            ),
            302: NOT_LOGGED_IN_RESPONSE,
            404: CONTEXT_NOT_FOUND_RESPONSE,
            405: OpenApiResponse(
                description=(
                    "Request was not processed due to one of the following reasons:\n"
                    "1. query node q, per type variable p or context value c was not provided.\n"
                    "2. o is not valid JSON.\n"
                    "3. l is not an integer or > 50, or p is neither true or false. "
                ),
            )
        }
    )

get_group_network_schema = extend_schema(
        summary="Returns the significant network edges connecting the input nodes q",
        description=f"""Returns for set of query nodes q all significant network edges connecting them
            if parameter m is false. If m equals true a minimal spanning tree between the sent set of nodes is requested
            and returned if available. The returned message states that edges or the minimal spanning tree weren't
            found if that is the case.
            e.g. input: q='["x0so0038","x0so3127","x0so0548"]', s="0.05", m="true", o='{TEST_OPTIONS_EXAMPLE}'
            """,
        parameters=[
            NODE_LIST_QUERY_PARAMETER,
            SPANNING_TREE_PARAMETER,
            THRESHOLD_PARAMETER,
            TEST_OPTIONS_PARAMETER,
        ],
        responses={
            200: OpenApiResponse(
                description="Successfully retrieved nodes and edges",
            ),
            405: OpenApiResponse(
                description=(
                    "Request was not processed due to one of the following reasons:\n"
                    "1. query nodes q are not valid JSON.\n"
                    "2. o is not valid JSON or has no valid testType."
                ),
            )
        }
    )

get_group_network_context_schema = extend_schema(
        summary="Returns the significant network edges connecting the input nodes q for a given context",
        description="""Returns for set of query nodes q all significant network edges connecting them
            if parameter m is false. If m equals true a minimal spanning tree between the sent set of nodes is requested
            and returned if available. The returned message states that edges or the minimal spanning tree weren't
            found if that is the case.
            The query is restricted to the currently selected context of the user which is derived from the users id,
            which requires that a user is logged in (otherwise the request fails) and the context value c of the
            selected context.
            e.g. input: q='["x0so0038","x0so3127","x0so0548"]', s="0.05", m="true", c="3"
            """,
        parameters=[
            CSRF_COOKIE_PARAMETER,
            SESSION_COOKIE_PARAMETER,
            CONTEXT_PARAMETER,
            NODE_LIST_QUERY_PARAMETER,
            SPANNING_TREE_PARAMETER,
            THRESHOLD_PARAMETER,
            CONTEXT_TEST_OPTIONS_PARAMETER,
        ],
        responses={
            200: OpenApiResponse(
                description="Successfully retrieved nodes and edges",
            ),
            302: NOT_LOGGED_IN_RESPONSE,
            404: CONTEXT_NOT_FOUND_RESPONSE,
            405: OpenApiResponse(
                description=(
                    "Request was not processed due to one of the following reasons:\n"
                    "1. query nodes q are not valid JSON or context value c was not provided.\n"
                    "2. o is not valid JSON."
                ),
            )
        }
    )

get_full_network_schema = extend_schema(
    summary="Returns the whole network",
    description=(
        "Returns all nodes (points) and the edges (links) selected by density, threshold, limit or "
        "per_node_limit (at least one is required), plus meta information, with degree and weighted "
        "degree on every point. testType (parametric or nonparametric) is required unless a context "
        "is selected via c, in which case only that context's variables and edges are used. With "
        "full_network_stats=true (requires threshold) the significant network is instead ranked and "
        "truncated to its top edges and nodes for the Full Network Statistics panel."
    ),
    parameters=[
        *WHOLE_NETWORK_PARAMETERS,
        OpenApiParameter(
            name='full_network_stats',
            description='true ranks the significant network and truncates it to its top edges and nodes. '
                        'Requires threshold.',
            required=False,
            type=OpenApiTypes.BOOL,
            location=OpenApiParameter.QUERY,
        ),
    ],
    responses={
        200: OpenApiResponse(description="The network, as meta, points and links"),
        **WHOLE_NETWORK_RESPONSES,
        405: OpenApiResponse(
            description="Invalid or missing parameters: none of density, threshold, limit or per_node_limit "
                        "given, a value out of range, no valid testType, or full_network_stats without threshold",
        ),
    },
)
