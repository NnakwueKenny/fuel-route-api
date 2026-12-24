from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase

from trips.dependencies import get_trip_planner
from trips.repositories.cities import CityRepository
from trips.repositories.stations import StationRepository


WICHITA = (37.69, -97.34)
KANSAS_CITY = (39.10, -94.60)
CHICAGO = (41.89, -87.62)

TOWNS = [
    ("Wichita", "KS", WICHITA, "3.40"),
    ("Kansas City", "MO", KANSAS_CITY, "3.00"),
    ("Chicago", "IL", CHICAGO, "3.90"),
]


class TripTestCase(TestCase):
    """Three towns with a station each. Everything is real except the calls to OSRM."""

    @classmethod
    def setUpTestData(cls) -> None:
        CityRepository().replace_all(
            [
                {"name": name, "state": state, "latitude": latitude, "longitude": longitude}
                for name, state, (latitude, longitude), _ in TOWNS
            ]
        )
        StationRepository().replace_all(
            [
                {
                    "opis_id": number,
                    "name": f"{name} STOP",
                    "address": "",
                    "city": name,
                    "state": state,
                    "price": Decimal(price),
                }
                for number, (name, state, _, price) in enumerate(TOWNS)
            ]
        )

    def setUp(self) -> None:
        for reset in (cache.clear, get_trip_planner.cache_clear):
            reset()
            self.addCleanup(reset)
