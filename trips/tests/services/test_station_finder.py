from itertools import pairwise
from unittest import TestCase
from unittest.mock import Mock

from trips.domain.entities import FuelStation
from trips.domain.errors import ServiceUnavailable
from trips.services.station_finder import StationFinder
from trips.tests.helpers import TRUCK, route_through


def station(city, latitude, longitude, price=3.0):
    return FuelStation(
        id=hash(city),
        name=f"{city} FUEL",
        address="I-70",
        city=city,
        state="KS",
        latitude=latitude,
        longitude=longitude,
        price=price,
    )


def finder_with(*stations):
    repository = Mock(all=Mock(return_value=list(stations)))
    return StationFinder(repository, TRUCK, corridor_miles=10, start_radius_miles=25)


class StationFinderTests(TestCase):
    def test_keeps_stations_close_to_the_road_in_order(self) -> None:
        finder = finder_with(
            station("Far end", 39.0, -97.0),
            station("Start", 39.0, -100.0),
            station("Five miles off", 39.0 + 5 / 69, -98.5),
            station("Fifteen miles off", 39.0 + 15 / 69, -98.5),
        )

        options = finder.find_options(route_through((39.0, -100.0), (39.0, -97.0)))

        self.assertEqual([o.city for o in options], ["Start", "Five miles off", "Far end"])
        self.assertAlmostEqual(options[1].miles_from_road, 5, delta=0.1)
        self.assertAlmostEqual(options[1].mile, options[2].mile / 2, delta=1)

    def test_no_station_near_the_start(self) -> None:
        finder = finder_with(station("Later on", 39.0, -98.0, price=3.219))

        first, second = finder.find_options(route_through((39.0, -100.0), (39.0, -97.0)))

        self.assertEqual(
            (first.mile, first.price, first.name), (0, 3.219, "No station on file here")
        )
        self.assertIn("Later on FUEL in Later on, KS, 107 miles away", first.note)
        self.assertEqual(second.note, "")

    def test_a_gap_longer_than_the_tank_is_bridged(self) -> None:
        finder = finder_with(station("Start", 39.0, -120.0), station("Finish", 39.0, -98.0))

        options = finder.find_options(route_through((39.0, -120.0), (39.0, -98.0)))

        self.assertEqual([bool(o.note) for o in options], [False, True, True, False])
        self.assertLess(max(b.mile - a.mile for a, b in pairwise(options)), 500)

    def test_reads_the_stations_once(self) -> None:
        finder = finder_with(station("Start", 39.0, -100.0))

        for _ in range(3):
            finder.find_options(route_through((39.0, -100.0), (39.0, -99.0)))

        finder.repository.all.assert_called_once()

    def test_says_what_to_do_when_the_prices_are_not_loaded(self) -> None:
        with self.assertRaisesRegex(ServiceUnavailable, "manage.py load_fuel_data"):
            finder_with().find_options(route_through((39.0, -100.0), (39.0, -97.0)))
