from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, OpenApiTypes


NOT_LOGGED_IN_RESPONSE = OpenApiResponse(
    description="Not logged in: the request is redirected to a login page instead of being processed.",
)

COLORS_PARAMETER = OpenApiParameter(
    name='colors',
    description='Name of the seaborn color palette used for the groups (default: tab10)',
    required=False,
    type=OpenApiTypes.STR,
    location=OpenApiParameter.QUERY,
)

DEFAULT_PARAMETER = OpenApiParameter(
    name='default',
    description='If set to a non-empty value, the response may be cached by the browser for one week',
    required=False,
    type=OpenApiTypes.STR,
    location=OpenApiParameter.QUERY,
)

COMPARE_CONTEXT_PARAMETERS = [
    OpenApiParameter(
        name='contextValue1',
        description='First context of a two-context comparison. Requires login and contextValue2; the two '
                    'contexts then replace c as the grouping and contextValue is ignored.',
        required=False,
        type=OpenApiTypes.INT,
        location=OpenApiParameter.QUERY,
    ),
    OpenApiParameter(
        name='contextValue2',
        description='Second context of a two-context comparison, see contextValue1',
        required=False,
        type=OpenApiTypes.INT,
        location=OpenApiParameter.QUERY,
    ),
]

WHOLE_NETWORK_PARAMETERS = [
    OpenApiParameter(
        name='testType',
        description='Which association scores to use. Required unless a context is selected via c, whose own '
                    'testType is used instead.',
        required=False,
        type=OpenApiTypes.STR,
        enum=['parametric', 'nonparametric'],
        location=OpenApiParameter.QUERY,
    ),
    OpenApiParameter(
        name='density',
        description='Keep this fraction of all possible edges, between 0 and 1. At least one of density, '
                    'threshold, limit or per_node_limit is required.',
        required=False,
        type=OpenApiTypes.FLOAT,
        location=OpenApiParameter.QUERY,
    ),
    OpenApiParameter(
        name='threshold',
        description='Keep edges with a p-value up to this threshold, between 0 and 1',
        required=False,
        type=OpenApiTypes.FLOAT,
        location=OpenApiParameter.QUERY,
    ),
    OpenApiParameter(
        name='limit',
        description='Maximum number of edges; values above 20000 are capped at 20000',
        required=False,
        type=OpenApiTypes.INT,
        location=OpenApiParameter.QUERY,
    ),
    OpenApiParameter(
        name='per_node_limit',
        description='Maximum number of edges per node, at least 1',
        required=False,
        type=OpenApiTypes.INT,
        location=OpenApiParameter.QUERY,
    ),
    OpenApiParameter(
        name='c',
        description="Context value of a context of the logged in user, to use that context's network instead "
                    "of the global one",
        required=False,
        type=OpenApiTypes.INT,
        location=OpenApiParameter.QUERY,
    ),
]

WHOLE_NETWORK_RESPONSES = {
    400: OpenApiResponse(description="A context was requested via c without being logged in"),
    404: OpenApiResponse(description="The context given via c was not found for the current user"),
}
