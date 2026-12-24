"""Test data, and stand-ins for OSRM so the tests never touch the network."""

from __future__ import annotations

from itertools import pairwise
from unittest.mock import Mock

from trips.domain.entities import FuelOption, Route, Vehicle
from trips.domain.geo import METRES_PER_MILE, miles_between


TRUCK = Vehicle(range_miles=500, miles_per_gallon=10)


def line_through(*points, steps=200):
    """A [lng, lat] line through (lat, lng) points, with `steps` pieces between each."""
    line = []
    for (lat1, lng1), (lat2, lng2) in pairwise(points):
        for step in range(steps):
            part = step / steps
            line.append([lng1 + (lng2 - lng1) * part, lat1 + (lat2 - lat1) * part])
    lat, lng = points[-1]
    return [*line, [lng, lat]]


def length_of(line):
    return sum(miles_between(a[1], a[0], b[1], b[0]) for a, b in pairwise(line))


def route_through(*points, steps=200):
    line = line_through(*points, steps=steps)
    return Route(miles=length_of(line), hours=length_of(line) / 60, line=line)


def osrm_reply(*points):
    """What requests.get() returns when OSRM finds a route through these points."""
    route = route_through(*points)
    body = {
        "code": "Ok",
        "routes": [
            {
                "distance": route.miles * METRES_PER_MILE,
                "duration": route.hours * 3600,
                "geometry": {"type": "LineString", "coordinates": route.line},
            }
        ],
    }
    return Mock(json=Mock(return_value=body))


def option(mile, price, **extra):
    details = {"name": f"Station at {mile}", "address": "", "city": "Town", "state": "TX"}
    return FuelOption(
        mile=mile, price=price, latitude=0, longitude=0, miles_from_road=0, **details, **extra
    )
