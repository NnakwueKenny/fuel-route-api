import tempfile
from decimal import Decimal
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from trips.models import City, Station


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
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cities = Path(folder.name, "cities.csv")
        self.prices = Path(folder.name, "prices.csv")
        self.cities.write_text(CITIES)
        self.prices.write_text(PRICES)

    def load(self):
        out = StringIO()
        call_command("load_fuel_data", cities=self.cities, prices=self.prices, stdout=out)
        return out.getvalue()

    def test_loads_us_stations_at_their_city(self) -> None:
        self.load()

        station = Station.objects.get(opis_id=7)
        self.assertEqual(str(station), "WOODSHED OF BIG CABIN (Big Cabin, OK)")
        self.assertEqual(station.price, Decimal("3.007"))
        self.assertFalse(
            Station.objects.filter(opis_id=10).exists(), "Canadian stations are left out"
        )

    def test_repeated_stations_keep_the_lowest_price(self) -> None:
        self.load()

        station = Station.objects.get(opis_id=9)
        self.assertEqual((station.name, station.price), ("DALLAS STOP #2", Decimal("3.259")))

    def test_a_city_in_several_counties_uses_the_main_one(self) -> None:
        self.load()

        self.assertEqual(City.objects.get(name="Dallas").latitude, 32.79)
        self.assertEqual(City.objects.get(name="Orlando").longitude, -81.37)

    def test_reports_stations_it_cannot_place(self) -> None:
        self.assertIn("Left out 1 stations", self.load())

    def test_loading_twice_changes_nothing(self) -> None:
        self.load()
        self.load()

        self.assertEqual((City.objects.count(), Station.objects.count()), (3, 2))
