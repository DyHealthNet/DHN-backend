from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiParameter, OpenApiResponse, OpenApiTypes

variables_schema = extend_schema(
        summary="Returns all possible variables grouped by their type",
        description='Returns all possible phenotype variables grouped by their type. If a contextValue and a session '
                    'is provided, the endpoint will return the variables that are available for the given contxt. ',
        parameters=[
            OpenApiParameter(
                name='csrftoken',
                description='The CSRF token provided in the request header.',
                required=False,
                type=OpenApiTypes.STR,
                location=OpenApiParameter.COOKIE,
            ),
            OpenApiParameter(
                name="sessionid",
                location=OpenApiParameter.COOKIE,
                required=False,
                description="Session cookie for authentication.",
                type=OpenApiTypes.STR,
            ),
            OpenApiParameter(
                name='contextValue',
                description='The value of the context which specifies at which tab it is supposed to be shown.',
                required=False,
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
            ),
        ],
        responses={
            200: OpenApiResponse(
                response={
                    'type': 'object',
                    'properties': {
                        'binaryCategorical': {'type': 'array', 'items': {'type': 'string'}},
                        'continuous': {'type': 'array', 'items': {'type': 'string'}},
                        'nonbinaryCategorical': {'type': 'array', 'items': {'type': 'string'}},
                        'variableLayers': {'type': 'object', 'description': 'Maps each variable to its layer'},
                        'availableLayers': {'type': 'array', 'items': {'type': 'string'}},
                        'variableSubLayers': {'type': 'object', 'description': 'Maps each variable to its subgroup'},
                        'layerSubLayers': {'type': 'object', 'description': 'Maps each layer to its subgroups'},
                    },
                },
                description='All possible phenotype variables grouped by their type, plus their layer information.',
            ),
        }
    )

colors_schema = extend_schema(
    summary="Returns a preview of the context colors or the colors of a palette",
    description=(
        "Without parameters, returns an HTML page showing the base, light and dark variants of the "
        "first five context colors. With the query parameter palette, returns five hex colors of "
        "that palette as JSON."
    ),
    parameters=[
        OpenApiParameter(
            name='palette',
            description='Name of a seaborn color palette, e.g. viridis',
            required=False,
            type=OpenApiTypes.STR,
            location=OpenApiParameter.QUERY,
        ),
    ],
    responses={
        200: OpenApiResponse(
            description="An HTML color preview, or {\"colors\": [...]} as JSON if palette is given",
        ),
    },
)

network_config_schema = extend_schema(
    summary="Returns the multiple testing correction used for the network",
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="The configured multiple testing correction",
            examples=[OpenApiExample(name="Correction", value={"correction": "bh"})],
        ),
    },
)
