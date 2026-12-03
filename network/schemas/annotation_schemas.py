from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiParameter, OpenApiResponse, OpenApiTypes


GEMINI_NOT_CONFIGURED_RESPONSE = OpenApiResponse(
    response=OpenApiTypes.OBJECT,
    description="Gemini is not configured on this server, or the request to it failed",
    examples=[OpenApiExample(name="Gemini failed", value={"error": "Could not get a label from Gemini. Please try again."})],
)

annotate_node_set_schema = extend_schema(
    summary="Generate a Gemini label and rationale for a set of nodes",
    description=(
        "Given a JSON body with a non-empty list node_ids, sends the nodes' names, groups, "
        "descriptions and xrefs to Gemini and returns one short label capturing their shared theme "
        "plus a one-sentence rationale. Returns 400 if node_ids is invalid and 502 if Gemini is not "
        "configured on this server or the request to it fails."
    ),
    request={
        'application/json': {
            'type': 'object',
            'required': ['node_ids'],
            'properties': {
                'node_ids': {
                    'type': 'array',
                    'items': {'type': 'string'},
                    'description': 'IDs of the nodes to annotate',
                },
            },
        },
    },
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Label generated",
            examples=[OpenApiExample(name="Label", value={"label": "...", "rationale": "..."})],
        ),
        400: OpenApiResponse(description="node_ids is not a non-empty list, or none of the nodes were found"),
        502: GEMINI_NOT_CONFIGURED_RESPONSE,
    },
)

run_community_annotation_schema = extend_schema(
    summary="Start a Community Annotation run (g:Profiler, Reactome and Gemini for every community)",
    request={
        'application/json': {
            'type': 'object',
            'required': ['communities'],
            'properties': {
                'communities': {
                    'type': 'object',
                    'description': 'Maps each community id to the list of its node ids',
                    'additionalProperties': {'type': 'array', 'items': {'type': 'string'}},
                },
                'resolution': {
                    'type': 'string',
                    'description': 'Resolution the communities were detected at',
                },
            },
            'example': {'communities': {'0': ['node1', 'node2'], '1': ['node3']}, 'resolution': '1.0'},
        },
    },
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Run started; poll runCommunityAnnotationStatus with the returned runId",
            examples=[OpenApiExample(name="Started", value={"status": "success", "runId": "3f9c9e2e-2b3a-4e9a-9a3a-1a2b3c4d5e6f"})],
        ),
        400: OpenApiResponse(description="communities is not a non-empty object containing at least one node ID"),
        502: GEMINI_NOT_CONFIGURED_RESPONSE,
    },
)

community_annotation_status_schema = extend_schema(
    summary="Get the status of a Community Annotation run",
    description=(
        "Given a runId returned by runCommunityAnnotation, returns the Celery status of the run. "
        "While running, result holds the current stage and progress. On SUCCESS, result maps each "
        "community id to its label, rationale and enrichment results, and reactomeFailed/"
        "gprofilerFailed flag whether that external service failed. On FAILURE, result and traceback "
        "describe the error."
    ),
    parameters=[
        OpenApiParameter(
            name='runId',
            description='runId returned by runCommunityAnnotation',
            required=True,
            type=OpenApiTypes.STR,
            location=OpenApiParameter.QUERY,
        ),
    ],
    responses={
        200: OpenApiResponse(description="The status of the run"),
        400: OpenApiResponse(description="No runId provided"),
    },
)
