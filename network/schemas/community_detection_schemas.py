from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiResponse, OpenApiTypes

from network.schemas.shared_parameters import WHOLE_NETWORK_PARAMETERS, WHOLE_NETWORK_RESPONSES


get_communities_schema = extend_schema(
    summary="Returns the whole network with community assignments for each requested resolution",
    description=(
        "Runs community detection on the whole network selected by density, threshold, limit or "
        "per_node_limit (at least one is required) and returns the same points and links as "
        "getFullNetwork, with one community_r<resolution> field per resolution on every point. meta "
        "holds the community count, modularity and conductance per resolution. testType "
        "(parametric or nonparametric) is required unless a context is selected via c. algorithm is "
        "one of leiden (default), louvain, infomap or hsbm, resolutions is a comma-separated list "
        "that only affects leiden, and seed defaults to 42."
    ),
    parameters=[
        *WHOLE_NETWORK_PARAMETERS,
        OpenApiParameter(
            name='algorithm',
            description='Community detection algorithm (default: leiden)',
            required=False,
            type=OpenApiTypes.STR,
            enum=['leiden', 'louvain', 'infomap', 'hsbm'],
            location=OpenApiParameter.QUERY,
        ),
        OpenApiParameter(
            name='resolutions',
            description='Comma-separated resolutions greater than 0, e.g. 0.5,1,2 (default: 0.2,0.5,1,1.5,2,3)',
            required=False,
            type=OpenApiTypes.STR,
            location=OpenApiParameter.QUERY,
        ),
        OpenApiParameter(
            name='seed',
            description='Random seed (default: 42)',
            required=False,
            type=OpenApiTypes.INT,
            location=OpenApiParameter.QUERY,
        ),
    ],
    responses={
        200: OpenApiResponse(description="The network with community assignments, as meta, points and links"),
        **WHOLE_NETWORK_RESPONSES,
        405: OpenApiResponse(
            description="Invalid or missing parameters: none of density, threshold, limit or per_node_limit "
                        "given, a value out of range, no valid testType, or an invalid algorithm, resolutions "
                        "or seed",
        ),
        503: OpenApiResponse(description="hsbm was requested but graph-tool is not installed on this server"),
    },
)
