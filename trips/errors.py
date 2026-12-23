"""Errors the API reports to the caller.

They extend DRF's APIException, so raising one anywhere below a view turns into a
response with the right status code and message.
"""

from rest_framework import status
from rest_framework.exceptions import APIException


class PlaceNotFound(APIException):
    status_code = status.HTTP_400_BAD_REQUEST


class NoRoute(APIException):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_detail = "There is no road between these two places."


class ServiceUnavailable(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
