import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from trips.repositories.cities import CityRepository
from trips.repositories.stations import StationRepository


CITIES = """ID,STATE_CODE,STATE_NAME,CITY,COUNTY,LATITUDE,LONGITUDE
1,OK,Oklahoma,"Big Cabin",Craig,36.53,-95.22
2,TX,Texas,Dallas,Collin,32.99,-96.79
3,TX,Texas,Dallas,Dallas,32.79,-96.80
4,FL,Florida,Orlando,Brevard,28.49,-80.58
5,FL,Florida,Orlando,Orange,28.53,-81.37
"""

PRICES = """OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price
7,WOODSHED OF BIG CABIN,"I-44, EXIT 283",Big Cabin      ,OK,307,3.00733333
9,DALLAS STOP,I-35,Dallas,TX,1,3.459
9,DALLAS STOP #2,I-35,Dallas,TX,1,3.259
9,DALLAS STOP,I-35,Dallas,TX,1,3.359
10,CALGARY STOP,HWY 1,Calgary,AB,1,1.5
11,NOWHERE STOP,I-10,Nowhere,TX,1,2.5
"""


class LoadFuelDataTests(TestCase):
    """Runs the real command, so it covers the importer and both repositories too."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cities_file = Path(folder.name, "cities.csv")
        self.prices_file = Path(folder.name, "prices.csv")
        self.cities_file.write_text(CITIES)
        self.prices_file.write_text(PRICES)
        self.output = self.load()
        self.stations = {station.city: station for station in StationRepository().all()}

    def load(self):
        out = StringIO()
        call_command("load_fuel_data", cities=self.cities_file, prices=self.prices_file, stdout=out)
        return out.getvalue()

    def test_loads_us_stations_only(self) -> None:
        self.assertEqual(set(self.stations), {"Big Cabin", "Dallas"})
        self.assertEqual(self.stations["Big Cabin"].name, "WOODSHED OF BIG CABIN")
        self.assertEqual(self.stations["Big Cabin"].price, 3.007)

    def test_repeated_stations_keep_the_lowest_price(self) -> None:
        dallas = self.stations["Dallas"]

        self.assertEqual((dallas.name, dallas.price), ("DALLAS STOP #2", 3.259))

    def test_a_city_in_several_counties_uses_the_main_one(self) -> None:
        self.assertEqual(self.stations["Dallas"].latitude, 32.79)
        self.assertEqual(CityRepository().find("Orlando", "FL").longitude, -81.37)

    def test_reports_what_it_did(self) -> None:
        self.assertIn("Loaded 3 cities and 2 stations.", self.output)
        self.assertIn("Left out 1 stations", self.output)
        self.assertIn("Nowhere, TX", self.output)

    def test_loading_twice_changes_nothing(self) -> None:
        self.assertEqual(self.load(), self.output)
        self.assertEqual(len(StationRepository().all()), 2)
