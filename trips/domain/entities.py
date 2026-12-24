"""The things this app talks about, as plain Python objects.

Nothing here knows about Django, the database or HTTP, so every layer can use them.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise

from .geo import miles_between


@dataclass(frozen=True)
class Place:
    name: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class Vehicle:
    range_miles: int
    miles_per_gallon: int


@dataclass(frozen=True)
class FuelStation:
    """A station from the price file, placed at the centre of its town."""

    id: int
    name: str
    address: str
    city: str
    state: str
    latitude: float
    longitude: float
    price: float


@dataclass(frozen=True)
class Route:
    """The drive from start to finish."""

    miles: float
    hours: float
    line: list[list[float]]  # [longitude, latitude] pairs, the order GeoJSON uses

    def mileposts(self) -> Iterator[tuple[float, float, float]]:
        """Yield (mile, latitude, longitude) at least once a mile along the road."""
        travelled = 0
        legs = []
        for (lng1, lat1), (lng2, lat2) in pairwise(self.line):
            length = miles_between(lat1, lng1, lat2, lng2)
            legs.append((travelled, length, lat1, lng1, lat2, lng2))
            travelled += length

        # The line is slightly shorter than the road it was drawn from, so
        # stretch our measurements to end at the distance OSRM gave.
        scale = self.miles / travelled if travelled else 1

        next_post = 0
        for start, length, lat1, lng1, lat2, lng2 in legs:
            while next_post <= start + length:
                part = (next_post - start) / length if length else 0
                yield (
                    next_post * scale,
                    lat1 + (lat2 - lat1) * part,
                    lng1 + (lng2 - lng1) * part,
                )
                next_post += 1
        yield self.miles, self.line[-1][1], self.line[-1][0]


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


@dataclass(frozen=True)
class FuelStop:
    """An option the plan uses, and how much to buy there."""

    option: FuelOption
    gallons: float

    @property
    def cost(self) -> float:
        return round(self.gallons * self.option.price, 2)


@dataclass(frozen=True)
class Trip:
    """The finished plan."""

    start: Place
    finish: Place
    miles: float
    hours: float
    stops: list[FuelStop]
    line: list[list[float]]

    @property
    def total_gallons(self) -> float:
        return sum(stop.gallons for stop in self.stops)

    @property
    def total_cost(self) -> float:
        return sum(stop.cost for stop in self.stops)
