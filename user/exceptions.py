from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is not None:
        # Handle dict errors
        if isinstance(response.data, dict):
            messages = []
            for key, value in response.data.items():
                if isinstance(value, (list, tuple)):
                    messages.append(str(value[0]))
                else:
                    messages.append(str(value))
            response.data = {"message": " ".join(messages)}

        # Handle list errors (non-field errors)
        elif isinstance(response.data, list):
            response.data = {"message": str(response.data[0])}

    else:
        # Non-DRF errors
        return Response(
            {"message": "Server error, please try again later."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return response
