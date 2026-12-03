from drf_spectacular.utils import extend_schema, OpenApiTypes, OpenApiParameter, OpenApiExample, OpenApiResponse

from network.schemas.shared_parameters import NOT_LOGGED_IN_RESPONSE

VARIABLE_LIST = {'type': 'array', 'items': {'type': 'string'}}
SUBLAYER_MAP = {'type': 'object', 'additionalProperties': VARIABLE_LIST}

# Fields shared by the createContext and filterContext request bodies.
SUBSET_PROPERTIES = {
    'connect': {
        'type': 'object',
        'description': 'How rules are combined inside a group (inside) and how groups are combined (outside)',
        'required': ['inside', 'outside'],
        'properties': {
            'inside': {'type': 'string', 'enum': ['AND', 'OR']},
            'outside': {'type': 'string', 'enum': ['AND', 'OR']},
        },
    },
    'conditions': {
        'type': 'object',
        'description': 'Maps each group name to its list of rules',
        'additionalProperties': {
            'type': 'array',
            'items': {
                'type': 'object',
                'required': ['column', 'operator', 'value'],
                'properties': {
                    'column': {'type': 'string', 'description': 'Variable, as "<name> (<id>)"'},
                    'operator': {
                        'type': 'string',
                        'enum': ['less than (<)', 'more than (>)', 'in', 'equals (=)', 'unequals (!=)', 'in range'],
                    },
                    'value': {'description': 'A value, or an object or list of objects holding it under "value"'},
                },
            },
        },
    },
    'variables': {**VARIABLE_LIST, 'description': 'Individually selected variables'},
    'variablesLayers': {**VARIABLE_LIST, 'description': 'Fully selected layers'},
    'variablesSubLayers': {**SUBLAYER_MAP, 'description': 'Selected subgroups per layer'},
    'missingnessVariables': {**VARIABLE_LIST, 'description': 'Variables that must not be missing'},
    'missingnessLayers': {**VARIABLE_LIST, 'description': 'Layers that must not have missing values'},
    'missingnessSubLayers': {**SUBLAYER_MAP, 'description': 'Subgroups per layer that must not have missing values'},
}

SUBSET_EXAMPLE = {
    "connect": {"inside": "AND", "outside": "OR"},
    "conditions": {
        "group-0": [
            {"column": "Sex (x0_sex)", "operator": "equals (=)", "value": {"label": "Male", "value": 1}},
        ],
        "group-1": [
            {
                "column": "Type of diabetes (x0dm02)",
                "operator": "in",
                "value": [
                    {"label": "Juvenile diabetes (type 1)", "value": 1},
                    {"label": "Adult diabetes (type 2)", "value": 2},
                ],
            },
        ],
    },
    "variables": ["Sex (x0_sex)", "Type of diabetes (x0dm02)"],
    "variablesLayers": ["phenotype", "metabolite"],
    "variablesSubLayers": {"phenotype": ["cardio"]},
    "missingnessVariables": ["Sex (x0_sex)"],
    "missingnessLayers": ["metabolite"],
    "missingnessSubLayers": {},
}


context_status_schema = extend_schema(
    summary="Get the status of a context-specific network calculation",
    description="Given a context_value, and the logged in user, this endpoint will return the status of the "
                "context-specific network calculation.",
    parameters=[
        OpenApiParameter(
            name='csrftoken',
            description='CSRF token for authentication.',
            required=False,
            type=OpenApiTypes.STR,
            location=OpenApiParameter.COOKIE,
        ),
        OpenApiParameter(
            name="sessionid",
            location=OpenApiParameter.COOKIE,
            required=True,
            description="Session cookie for authentication.",
            type=OpenApiTypes.STR,
        ),
        OpenApiParameter(
            name='context_value',
            description='context_value of the user-specific context',
            required=True,
            type=OpenApiTypes.INT,
        )
    ],
    responses={
        302: NOT_LOGGED_IN_RESPONSE,
        200: OpenApiResponse(
            description="Successfully retrieved the status of the context\n"
                        "Can either be 'PENDING', 'SUCCESS', 'ERROR' or 'null'.\n"
                        "On 'SUCCESS', 'result' is an object with 'success' (bool), "
                        "'removed_variables' (list of raw variable ids moDiNA dropped because "
                        "they had no usable variation in this context) and "
                        "'dropped_edge_count' (number of pairwise associations moDiNA could not "
                        "compute a valid test statistic for).",
        )
    }
)

create_context_schema = extend_schema(
    summary="Provided a combination of parameters, lets a user create a context-specific network",
    description="Provided a combination of parameters with which the patients are subsampled, this endpoint will "
                "start the calculation of a context-specific network.",
    parameters=[
        OpenApiParameter(
            name="sessionid",
            location=OpenApiParameter.COOKIE,
            required=True,
            description="Session cookie for authentication.",
            type=OpenApiTypes.STR,
        ),
        OpenApiParameter(
            name="csrftoken",
            location=OpenApiParameter.COOKIE,
            required=True,
            description="CSRF token for authentication.",
            type=OpenApiTypes.STR,
        ),
    ],
    request={
        'application/json': {
            'type': 'object',
            'required': ['connect', 'conditions', 'contextName', 'contextValue', 'testType', 'correction'],
            'properties': {
                **SUBSET_PROPERTIES,
                'contextName': {'type': 'string', 'description': 'Display name of the context'},
                'contextValue': {'type': 'integer', 'description': 'Tab the context is shown at'},
                'testType': {'type': 'string', 'enum': ['parametric', 'nonparametric']},
                'correction': {'type': 'string', 'enum': ['bh', 'by']},
            },
        },
    },
    examples=[
        OpenApiExample(
            name="Example request body",
            value={
                **SUBSET_EXAMPLE,
                "contextName": "example",
                "contextValue": 2,
                "testType": "parametric",
                "correction": "bh",
            },
            request_only=True,
        ),
    ],
    responses={
        302: NOT_LOGGED_IN_RESPONSE,
        400: OpenApiResponse(
            description="The rules or variable selection are invalid, e.g. too few variables remain after filtering",
        ),
        200: OpenApiResponse(
            description="Context-specific network calculation started successfully",
            examples={
                "application/json": {
                    "status": "success",
                    "message": "Context creation started"
                }
            },
        ),
        405: OpenApiResponse(
            description=(
                "Request was not processed due to one of the following reasons:\n"
                "1. No context parameters were provided.\n"
                "2. testType or correction is missing or invalid."
            ),
            examples={
                "No parameters": {
                    "value": {
                        "status": "error",
                        "message": "No context parameters provided"
                    }
                },
                "Invalid parameters": {
                    "value": {
                        "status": "error",
                        "message": "Invalid context parameters provided"
                    }
                },
            },
        ),
        429: OpenApiResponse(
            description="Request was not processed due to one of the following reasons:\n"
                        "1. Only one context calculation is allowed at a time.\n"
                        "2. Max number of contexts reached.",
            examples={
                "Only one context": {
                    "value": {
                        "status": "error",
                        "message": "You can only start one context creation at a time."
                    }
                },
                "Max number of contexts": {
                    "value": {
                        "status": "error",
                        "message": "You can only create up to 5 objects."
                    }
                },
            }
        )
    }
)



filter_context_schema = extend_schema(
    summary="Provided a combination of parameters, returns a number with the remaining users after subsetting",
    description="Provided a combination of parameters with which the patients are subsetted, this endpoint will "
                "return the number of patients, a context-specific network would include. Note that if, in the backend,"
                "the option 'PRESERVE_PRIVACY' is set, the number of patients returned will be an approximation.",
    parameters=[
        OpenApiParameter(
            name='csrftoken',
            description='The CSRF token provided in the request header',
            required=True,
            type=OpenApiTypes.STR,
            location=OpenApiParameter.COOKIE,
        ),
        OpenApiParameter(
            name="sessionid",
            location=OpenApiParameter.COOKIE,
            required=True,
            description="Session cookie for authentication.",
            type=OpenApiTypes.STR,
        ),
    ],
    request={
        'application/json': {
            'type': 'object',
            'required': ['connect', 'conditions'],
            'properties': SUBSET_PROPERTIES,
        },
    },
    examples=[
        OpenApiExample(
            name="Example request body",
            value=SUBSET_EXAMPLE,
            request_only=True,
        ),
    ],
    responses={
        302: NOT_LOGGED_IN_RESPONSE,
        200: OpenApiResponse(
            description="Successfully retrieved the number of patients after subsetting",
            examples={
                "application/json": {
                    "result": 100
                }
            }
        ),
        405: OpenApiResponse(
            description=(
                "Request was not processed due to one of the following reasons:\n"
                "1. No context parameters were provided.\n"
                "2. Invalid context parameters were provided."
            ),
            examples={
                "No parameters": {
                    "value": {
                        "status": "error",
                        "message": "No context parameters provided"
                    }
                },
                "Invalid parameters": {
                    "value": {
                        "status": "error",
                        "message": "Invalid context parameters provided"
                    }
                },
            },
        ),
    }
)

delete_context_schema = extend_schema(
        summary="Delete a context of a user",
        description=(
                "Delete a context of a user from all related tables given the context value. User must be logged in. "
                'Send the context value as a JSON request body, e.g. {"contextValue": 1}.'
        ),
        parameters=[
            OpenApiParameter(
                name='csrftoken',
                description='The CSRF token provided in the request header.',
                required=True,
                type=OpenApiTypes.STR,
                location=OpenApiParameter.COOKIE,
            ),
            OpenApiParameter(
                name="sessionid",
                location=OpenApiParameter.COOKIE,
                required=True,
                description="Session cookie for authentication.",
                type=OpenApiTypes.STR,
            ),
        ],
        responses={
            200: OpenApiResponse(
                description="Successfully deleted the context",
                examples={
                    "application/json": {
                        "status": "success",
                        "message": "Context deleted successfully"
                    }
                }
            ),
            400: OpenApiResponse(
                description="No context value provided",
                examples={
                    "application/json": {
                        "status": "error",
                        "message": "No contextValue provided."
                    }
                }
            ),
            401: OpenApiResponse(
                description="Unauthorized",
                examples={
                    "application/json": {
                        "status": "error",
                        "message": "Permission denied. User not authenticated"
                    }
                }
            ),
            404: OpenApiResponse(
                description="Context not found",
                examples={
                    "application/json": {
                        "status": "error",
                        "message": "Context not found"
                    }
                }
            ),
        }
    )

variable_info_schema = extend_schema(
        summary="Get distribution statistics for the given variable",
        description=(
                "Get distribution statistics for the given variable Id to be shown to "
                "the user during context creation and filtering"
        ),
        parameters=[
            OpenApiParameter(
                name='variableId',
                description='The variable ID for which the distribution is required',
                required=True,
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
            ),
        ],
        responses={
            200: OpenApiResponse(
                description="Successfully retrieved the distribution statistics",
                examples={
                    "application/json": {
                        "result": [0, 5],
                        "type": "bar",
                        "distribution": {
                            'values': [0, 1, 2, 3, 4, 5],
                            'labels': ['0', '1', '2', '3', '4', '5']
                        }
                    }
                }
            ),
            400: OpenApiResponse(
                description="No variable ID provided",
            ),
            404: OpenApiResponse(
                description="Variable not found",
            )
        }
    )

retrieve_context_schema = extend_schema(
        summary="Retrieve Contexts for the current user",
        description=(
                "Get all (for the configured values / tabs [1,MAX_CONTEXT_PER_USER]) Contexts saved in the database "
                "for the current user, based on the session. Tabs without a saved context, and all tabs if the user "
                "is not logged in, are returned as empty default entries."
        ),
        parameters=[
            OpenApiParameter(
                name='fields',
                description='Comma-separated list of fields to return for each context, e.g. contextName,status',
                required=False,
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
            ),
            OpenApiParameter(
                name='csrftoken',
                description='The CSRF token for authentication.',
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
        ],
        responses={
            200: OpenApiResponse(description="One entry per tab, under result"),
        },
    )


