"""Turns the app's own errors into HTTP answers."""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from trips.domain.errors import NoRoute, PlaceNotFound, ServiceUnavailable, TripError


STATUS_CODES = {
    PlaceNotFound: status.HTTP_400_BAD_REQUEST,
    NoRoute: status.HTTP_422_UNPROCESSABLE_ENTITY,
    ServiceUnavailable: status.HTTP_502_BAD_GATEWAY,
}


def status_code_for(error: TripError) -> int:
    return STATUS_CODES[type(error)]


def handle_error(error: Exception, context: dict) -> Response | None:
    """Django REST Framework calls this when a view raises. See REST_FRAMEWORK in settings."""
    if isinstance(error, TripError):
        return Response({"detail": str(error)}, status=status_code_for(error))
    return exception_handler(error, context)
