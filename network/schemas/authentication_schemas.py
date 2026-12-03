from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiParameter, OpenApiResponse
from drf_spectacular.types import OpenApiTypes


def status_response(description, status, message):
    """A {status, message} JSON response, the shape all of these views answer with."""
    return OpenApiResponse(
        response={
            'type': 'object',
            'properties': {
                'status': {'type': 'string'},
                'message': {'type': 'string'},
            },
        },
        description=description,
        examples=[OpenApiExample(name=description, value={'status': status, 'message': message})],
    )


login_schema = extend_schema(
    summary="Logs in user",
    description="Logs a user in using their username and password.",
    parameters=[
        OpenApiParameter(
            name='csrftoken',
            description='The CSRF token provided in the request header.',
            required=False,
            type=OpenApiTypes.STR,
            location=OpenApiParameter.COOKIE,
        ),
    ],
    request={
        'application/json': {
            'type': 'object',
            'required': ['username', 'password'],
            'properties': {
                'username': {'type': 'string', 'description': 'Name of user'},
                'password': {'type': 'string', 'format': 'password', 'description': 'Password of user'},
            },
        },
    },
    responses={
        200: status_response('Login successful.', 'success', 'Logged in successfully'),
        401: status_response('Invalid credentials.', 'error', 'Invalid username or password'),
    },
)

register_schema = extend_schema(
    summary="Register a new user",
    description="Registers a new user with a username and password if not already registered/ "
                "username already exists. If the registration is successful, the user is logged in.",
    parameters=[
        OpenApiParameter(
            name='csrftoken',
            description='The CSRF token for authentication.',
            required=False,
            type=OpenApiTypes.STR,
            location=OpenApiParameter.COOKIE,
        ),
    ],
    request={
        'application/json': {
            'type': 'object',
            'required': ['username', 'password'],
            'properties': {
                'username': {'type': 'string', 'description': 'Name of user'},
                'password': {'type': 'string', 'format': 'password', 'description': 'Password of user'},
            },
        },
    },
    responses={
        200: status_response('Registration successful.', 'success', 'Signed up and logged in successfully'),
        401: status_response('Username already exists.', 'error', 'Username already exists'),
    }
)

logout_schema = extend_schema(
    summary="Log out user",
    description="Logs the current user out if they are logged in",
    parameters=[
        OpenApiParameter(
            name='csrftoken',
            description='The CSRF token for authentication.',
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
    request=None,
    responses={
        200: status_response('Logout successful.', 'success', 'Logged out successfully'),
        400: status_response('No active session to log out from.', 'error', 'No active session to log out from.'),
    }
)

check_login_schema = extend_schema(
    summary="Get the login status of the current user",
    description=(
        "Check the login status of the current user based on the session. (If logged in, the username "
        "is returned.) "
    ),
    parameters=[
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
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="User is logged in.",
            examples=[OpenApiExample(name="Logged in", value={"is_logged_in": True, "username": "example_user"})],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="User is not logged in.",
            examples=[OpenApiExample(name="Not logged in", value={"is_logged_in": False})],
        ),
    }
)
