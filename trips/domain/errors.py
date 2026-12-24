"""What can go wrong while planning a trip.

These know nothing about HTTP. `api/errors.py` decides which status code each one gets.
"""


class TripError(Exception):
    """Base class. The message is written for the person who asked."""


class PlaceNotFound(TripError):
    pass


class NoRoute(TripError):
    pass


class ServiceUnavailable(TripError):
    pass
