"""Django management command that loads the US cities and Spotter's fuel prices."""

import csv
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from trips.models import City, Station
from trips.places import STATES, search_name


# Some cities are listed once per county they spread into. We want the county
# the city is really in. That is usually the one named after it, or failing that
# the first; these are the exceptions.
MAIN_COUNTY = {
    ("Austin", "TX"): "Travis",
    ("Cincinnati", "OH"): "Hamilton",
    ("Columbia", "SC"): "Richland",
    ("Houston", "TX"): "Harris",
    ("Oklahoma City", "OK"): "Oklahoma",
    ("Orlando", "FL"): "Orange",
}


class Command(BaseCommand):
    help = "Load the US city list and the fuel prices, replacing what is there."

    def add_arguments(self, parser):
        data = settings.BASE_DIR / "data"
        parser.add_argument("--cities", default=data / "us_cities.csv")
        parser.add_argument("--prices", default=data / "fuel-prices-for-be-assessment.csv")

    @transaction.atomic
    def handle(self, *args, **options):
        City.objects.all().delete()  # takes the stations with it
        City.objects.bulk_create(read_cities(options["cities"]))
        cities = {(city.search_name, city.state): city for city in City.objects.all()}

        rows = cheapest_row_per_station(options["prices"])
        stations, unplaced = [], []
        for row in rows:
            city = cities.get((search_name(row["City"]), row["State"]))
            if city is None:
                unplaced.append(row)
                continue
            stations.append(
                Station(
                    opis_id=row["OPIS Truckstop ID"],
                    name=row["Truckstop Name"].strip(),
                    address=row["Address"].strip(),
                    city=city,
                    price=row["Retail Price"],
                )
            )
        Station.objects.bulk_create(stations)

        self.stdout.write(
            self.style.SUCCESS(f"Loaded {len(cities)} cities and {len(stations)} stations.")
        )
        if unplaced:
            self.stdout.write(
                f"Left out {len(unplaced)} stations whose city is not in the city list:"
            )
            for town in sorted({f"{row['City'].strip()}, {row['State']}" for row in unplaced}):
                self.stdout.write(f"  {town}")


def read_cities(path) -> list[City]:
    chosen = {}
    with open(path, encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            key = search_name(row["CITY"]), row["STATE_CODE"]
            if key not in chosen or is_main_county(row):
                chosen[key] = row

    return [
        City(
            search_name=name,
            name=row["CITY"],
            state=state,
            latitude=row["LATITUDE"],
            longitude=row["LONGITUDE"],
        )
        for (name, state), row in chosen.items()
    ]


def is_main_county(row: dict) -> bool:
    city, county = row["CITY"], row["COUNTY"]
    main = MAIN_COUNTY.get((city, row["STATE_CODE"]))
    return county == main if main else county == city


def cheapest_row_per_station(path) -> list[dict]:
    """One row per US station.

    The file repeats some stations at different prices with nothing to say which
    is current. We keep the lowest.
    """
    us_states = set(STATES.values())
    stations = {}
    with open(path, encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if row["State"] not in us_states:
                continue
            row["Retail Price"] = Decimal(row["Retail Price"]).quantize(Decimal("0.001"))
            kept = stations.get(row["OPIS Truckstop ID"])
            if kept is None or row["Retail Price"] < kept["Retail Price"]:
                stations[row["OPIS Truckstop ID"]] = row
    return list(stations.values())
