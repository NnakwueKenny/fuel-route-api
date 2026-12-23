from itertools import pairwise

from django.test import TestCase

from trips.errors import ServiceUnavailable
from trips.models import City, Station
from trips.stations import fuel_options

from .helpers import forget_stations, route_through


def add_station(name, latitude, longitude, price=3):
    city = City.objects.create(
        search_name=name, name=name, state="KS", latitude=latitude, longitude=longitude
    )
    Station.objects.create(
        opis_id=city.id, name=f"{name} FUEL", address="I-70", city=city, price=price
    )


class FuelOptionTests(TestCase):
    def setUp(self) -> None:
        forget_stations()
        self.addCleanup(forget_stations)

    def test_keeps_stations_close_to_the_road_in_order(self) -> None:
        add_station("Far end", 39.0, -97.0)
        add_station("Start", 39.0, -100.0)
        add_station("Five miles off", 39.0 + 5 / 69, -98.5)
        add_station("Fifteen miles off", 39.0 + 15 / 69, -98.5)

        options = fuel_options(route_through((39.0, -100.0), (39.0, -97.0)))

        self.assertEqual([o.city for o in options], ["Start", "Five miles off", "Far end"])
        self.assertAlmostEqual(options[1].miles_from_road, 5, delta=0.1)
        self.assertAlmostEqual(options[1].mile, options[2].mile / 2, delta=1)

    def test_no_station_near_the_start(self) -> None:
        add_station("Later on", 39.0, -98.0, price=3.219)

        first, second = fuel_options(route_through((39.0, -100.0), (39.0, -97.0)))

        self.assertEqual(
            (first.mile, first.price, first.name), (0, 3.219, "No station on file here")
        )
        self.assertIn("Later on FUEL in Later on, KS, 107 miles away", first.note)
        self.assertEqual(second.note, "")

    def test_says_what_to_do_when_the_prices_are_not_loaded(self) -> None:
        with self.assertRaisesMessage(ServiceUnavailable, "manage.py load_fuel_data"):
            fuel_options(route_through((39.0, -100.0), (39.0, -97.0)))

    def test_a_gap_longer_than_the_tank_is_bridged(self) -> None:
        add_station("Start", 39.0, -120.0)
        add_station("Finish", 39.0, -98.0)

        options = fuel_options(route_through((39.0, -120.0), (39.0, -98.0)))

        miles = [o.mile for o in options]
        self.assertEqual([bool(o.note) for o in options], [False, True, True, False])
        self.assertLess(max(b - a for a, b in pairwise(miles)), 500)
