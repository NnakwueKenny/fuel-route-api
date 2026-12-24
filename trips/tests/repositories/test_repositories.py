from decimal import Decimal

from django.test import TestCase

from trips.domain.entities import Place
from trips.repositories.cities import CityRepository
from trips.repositories.stations import StationRepository


SAINT_LOUIS = {"name": "Saint Louis", "state": "MO", "latitude": 38.64, "longitude": -90.32}
STATION = {
    "opis_id": 605,
    "name": "QUIKTRIP #605",
    "address": "I-270, EXIT 33",
    "city": "St. Louis",
    "state": "MO",
    "price": Decimal("2.899"),
}


class RepositoryTests(TestCase):
    def setUp(self) -> None:
        self.cities = CityRepository()
        self.stations = StationRepository()
        self.cities.replace_all([SAINT_LOUIS])

    def test_a_city_is_found_however_saint_is_written(self) -> None:
        for name in ["Saint Louis", "St. Louis", "st louis", " ST LOUIS "]:
            with self.subTest(name):
                place = self.cities.find(name, "MO")
                self.assertEqual(place, Place("Saint Louis, MO", 38.64, -90.32))

        self.assertIsNone(self.cities.find("Saint Louis", "IL"))

    def test_a_station_takes_the_position_of_its_city(self) -> None:
        unplaced = self.stations.replace_all([STATION])

        [station] = self.stations.all()
        self.assertEqual(unplaced, [])
        self.assertEqual((station.name, station.price), ("QUIKTRIP #605", 2.899))
        self.assertEqual((station.city, station.latitude), ("Saint Louis", 38.64))

    def test_stations_in_unknown_cities_are_handed_back(self) -> None:
        lost = {**STATION, "opis_id": 1, "city": "Nowhere"}

        self.assertEqual(self.stations.replace_all([STATION, lost]), [lost])
        self.assertEqual(len(self.stations.all()), 1)

    def test_replacing_twice_changes_nothing(self) -> None:
        self.stations.replace_all([STATION])
        self.stations.replace_all([STATION])

        self.assertEqual(len(self.stations.all()), 1)
