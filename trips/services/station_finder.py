"""Finds where the truck could buy fuel along a route."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from functools import cached_property
from math import floor

from trips.domain.entities import FuelOption, FuelStation, Route, Vehicle
from trips.domain.errors import ServiceUnavailable
from trips.domain.geo import miles_between
from trips.repositories.stations import StationRepository


# Stations are grouped into squares a quarter of a degree wide. That is over
# 11 miles anywhere in the lower 48 states, so every station within 10 miles of
# a point is in the point's own square or one of the eight around it.
SQUARES_PER_DEGREE = 4


class StationFinder:
    def __init__(
        self,
        stations: StationRepository,
        vehicle: Vehicle,
        corridor_miles: int,
        start_radius_miles: int,
    ) -> None:
        self.repository = stations
        self.vehicle = vehicle
        self.corridor_miles = corridor_miles
        self.start_radius_miles = start_radius_miles

    def find_options(self, route: Route) -> list[FuelOption]:
        """Where the truck could fill up on this route, in the order it gets there."""
        options = self._stations_along(route)
        options += self._placeholders(route, options)
        return sorted(options, key=lambda option: option.mile)

    @cached_property
    def _stations(self) -> list[FuelStation]:
        """Every station, read from the database once and then kept in memory."""
        stations = self.repository.all()
        if not stations:
            raise ServiceUnavailable("No fuel prices yet. Run: python manage.py load_fuel_data")
        return stations

    @cached_property
    def _squares(self) -> dict[tuple[int, int], list[FuelStation]]:
        squares = defaultdict(list)
        for station in self._stations:
            squares[square_of(station.latitude, station.longitude)].append(station)
        return squares

    def _stations_near(self, latitude: float, longitude: float) -> Iterator[FuelStation]:
        row, column = square_of(latitude, longitude)
        for r in (row - 1, row, row + 1):
            for c in (column - 1, column, column + 1):
                yield from self._squares.get((r, c), ())

    def _stations_along(self, route: Route) -> list[FuelOption]:
        closest = {}
        for mile, latitude, longitude in route.mileposts():
            for station in self._stations_near(latitude, longitude):
                away = miles_between(latitude, longitude, station.latitude, station.longitude)
                if away > self.corridor_miles:
                    continue
                if station.id not in closest or away < closest[station.id][0]:
                    closest[station.id] = away, mile, station

        return [make_option(station, mile, away) for away, mile, station in closest.values()]

    def _placeholders(self, route: Route, options: list[FuelOption]) -> list[FuelOption]:
        """Fill the gaps in the price file.

        It has no stations around Houston, for one, and seven towns in all of
        California. Where the truck could not start, or would run dry before the
        next station, assume it can fill up on the way at the price of the nearest
        station we do know, and say so in the answer.
        """
        at_start = [option for option in options if option.mile <= self.start_radius_miles]
        further_on = sorted(option.mile for option in options if option not in at_start)
        needed = [] if at_start else [0]

        # Two miles short of the full range, as the optimiser rounds to whole miles.
        reach = self.vehicle.range_miles - 2
        here = 0
        for there in [*further_on, route.miles]:
            while there - here > reach:
                here += reach
                needed.append(here)
            here = there

        return [self._placeholder_at(mile, route) for mile in needed]

    def _placeholder_at(self, wanted_mile: float, route: Route) -> FuelOption:
        mile, latitude, longitude = min(
            route.mileposts(), key=lambda post: abs(post[0] - wanted_mile)
        )

        def distance_to(station: FuelStation) -> float:
            return miles_between(latitude, longitude, station.latitude, station.longitude)

        nearest = min(self._stations, key=distance_to)
        return FuelOption(
            mile=mile,
            price=nearest.price,
            name="No station on file here",
            address="",
            city="",
            state="",
            latitude=latitude,
            longitude=longitude,
            miles_from_road=0,
            note=(
                f"Price taken from {nearest.name} in {nearest.city}, {nearest.state}, "
                f"{distance_to(nearest):.0f} miles away."
            ),
        )


def square_of(latitude: float, longitude: float) -> tuple[int, int]:
    return floor(latitude * SQUARES_PER_DEGREE), floor(longitude * SQUARES_PER_DEGREE)


def make_option(station: FuelStation, mile: float, away: float) -> FuelOption:
    return FuelOption(
        mile=mile,
        price=station.price,
        name=station.name,
        address=station.address,
        city=station.city,
        state=station.state,
        latitude=station.latitude,
        longitude=station.longitude,
        miles_from_road=away,
    )
