"""Distances on the earth's surface."""

from __future__ import annotations

from math import asin, cos, radians, sin, sqrt


EARTH_RADIUS_MILES = 3958.8
METRES_PER_MILE = 1609.344


def miles_between(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Straight-line distance between two points on the earth (haversine)."""
    lat1, lng1, lat2, lng2 = radians(lat1), radians(lng1), radians(lat2), radians(lng2)
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * asin(sqrt(h))
