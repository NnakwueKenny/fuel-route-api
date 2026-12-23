"""Find where the truck could buy fuel along a route."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from math import floor

from django.conf import settings

from .errors import ServiceUnavailable
from .geo import miles_between
from .models import Station
from .osrm import Route


# Stations are grouped into squares a quarter of a degree wide. That is over
# 11 miles anywhere in the lower 48 states, so every station within 10 miles of
# a point is in the point's own square or one of the eight around it.
SQUARES_PER_DEGREE = 4


@dataclass(frozen=True)
class FuelOption:
    """Somewhere the truck could buy fuel on this trip."""

    mile: float
    price: float
    name: str
    address: str
    city: str
    state: str
    latitude: float
    longitude: float
    miles_from_road: float
    note: str = ""


@lru_cache
def load_stations() -> list[Station]:
    """Every station, read from the database once and then kept in memory."""
    stations = list(Station.objects.select_related("city"))
    if not stations:
        raise ServiceUnavailable("No fuel prices yet. Run: python manage.py load_fuel_data")
    return stations


@lru_cache
def stations_by_square() -> dict[tuple[int, int], list[Station]]:
    squares = defaultdict(list)
    for station in load_stations():
        squares[square_of(station.city.latitude, station.city.longitude)].append(station)
    return squares


def square_of(latitude: float, longitude: float) -> tuple[int, int]:
    return floor(latitude * SQUARES_PER_DEGREE), floor(longitude * SQUARES_PER_DEGREE)


def stations_near(latitude: float, longitude: float) -> Iterator[Station]:
    squares = stations_by_square()
    row, column = square_of(latitude, longitude)
    for r in (row - 1, row, row + 1):
        for c in (column - 1, column, column + 1):
            yield from squares.get((r, c), ())


def fuel_options(route: Route) -> list[FuelOption]:
    """Where the truck could fill up on this route, in the order it gets there."""
    options = stations_along(route)
    return sorted(options + placeholders(route, options), key=lambda option: option.mile)


def stations_along(route: Route) -> list[FuelOption]:
    closest = {}
    for mile, latitude, longitude in route.mileposts():
        for station in stations_near(latitude, longitude):
            away = miles_between(latitude, longitude, station.city.latitude, station.city.longitude)
            if away > settings.CORRIDOR_MILES:
                continue
            if station.id not in closest or away < closest[station.id][0]:
                closest[station.id] = away, mile, station

    return [make_option(station, mile, away) for away, mile, station in closest.values()]


def placeholders(route: Route, options: list[FuelOption]) -> list[FuelOption]:
    """Fill the gaps in the price file.

    It has no stations around Houston, for one, and seven towns in all of
    California. Where the truck could not start, or would run dry before the
    next station, assume it can fill up on the way at the price of the nearest
    station we do know, and say so in the answer.
    """
    at_start = [option for option in options if option.mile <= settings.START_RADIUS_MILES]
    further_on = sorted(option.mile for option in options if option not in at_start)
    needed = [] if at_start else [0]

    # Two miles short of the full range, as the planner rounds to whole miles.
    reach = settings.TANK_RANGE_MILES - 2
    here = 0
    for there in [*further_on, route.miles]:
        while there - here > reach:
            here += reach
            needed.append(here)
        here = there

    return [placeholder_at(mile, route) for mile in needed]


def placeholder_at(wanted_mile: float, route: Route) -> FuelOption:
    mile, latitude, longitude = min(route.mileposts(), key=lambda post: abs(post[0] - wanted_mile))
    station = min(
        load_stations(),
        key=lambda s: miles_between(latitude, longitude, s.city.latitude, s.city.longitude),
    )
    away = miles_between(latitude, longitude, station.city.latitude, station.city.longitude)
    return FuelOption(
        mile=mile,
        price=float(station.price),
        name="No station on file here",
        address="",
        city="",
        state="",
        latitude=latitude,
        longitude=longitude,
        miles_from_road=0,
        note=f"Price taken from {station.name} in {station.city}, {away:.0f} miles away.",
    )


def make_option(station: Station, mile: float, away: float) -> FuelOption:
    return FuelOption(
        mile=mile,
        price=float(station.price),
        name=station.name,
        address=station.address,
        city=station.city.name,
        state=station.city.state,
        latitude=station.city.latitude,
        longitude=station.city.longitude,
        miles_from_road=away,
    )
