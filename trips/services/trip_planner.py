"""Plans a trip from start to finish. This is the file that shows the steps in order."""

from __future__ import annotations

from math import ceil

from trips.clients.osrm import OsrmClient
from trips.domain.entities import Trip
from trips.domain.errors import PlaceNotFound

from .fuel_optimiser import FuelOptimiser
from .place_finder import PlaceFinder
from .station_finder import StationFinder


# Plenty for a smooth line on a map, without sending every bend in the road.
MAX_LINE_POINTS = 3000


class TripPlanner:
    def __init__(
        self,
        places: PlaceFinder,
        router: OsrmClient,
        stations: StationFinder,
        optimiser: FuelOptimiser,
    ) -> None:
        self.places = places
        self.router = router
        self.stations = stations
        self.optimiser = optimiser

    def plan(self, start_text: str, finish_text: str) -> Trip:
        start = self.places.find(start_text)
        finish = self.places.find(finish_text)
        if start == finish:
            raise PlaceNotFound("The start and finish are the same place.")

        route = self.router.get_route(start, finish)
        options = self.stations.find_options(route)
        stops = self.optimiser.choose_stops(options, route.miles)

        return Trip(
            start=start,
            finish=finish,
            miles=route.miles,
            hours=route.hours,
            stops=stops,
            line=thin_out(route.line),
        )


def thin_out(line: list[list[float]]) -> list[list[float]]:
    step = ceil(len(line) / MAX_LINE_POINTS)
    thinned = line[::step]
    if thinned[-1] != line[-1]:
        thinned.append(line[-1])
    return thinned
