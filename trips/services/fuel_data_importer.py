"""Cleans the two data files and loads them into the database."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from trips.domain.us_states import STATES
from trips.repositories.cities import CityRepository, search_name
from trips.repositories.stations import StationRepository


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


@dataclass(frozen=True)
class ImportResult:
    cities: int
    stations: int
    unplaced: list[dict]


class FuelDataImporter:
    def __init__(self, cities: CityRepository, stations: StationRepository) -> None:
        self.cities = cities
        self.stations = stations

    def load(self, cities_file: Path, prices_file: Path) -> ImportResult:
        """Replace everything in the database with what is in the files."""
        city_count = self.cities.replace_all(read_cities(cities_file))
        prices = read_prices(prices_file)
        unplaced = self.stations.replace_all(prices)
        return ImportResult(city_count, len(prices) - len(unplaced), unplaced)


def read_cities(path: Path) -> list[dict]:
    """One row per city."""
    chosen = {}
    with open(path, encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            key = search_name(row["CITY"]), row["STATE_CODE"]
            if key not in chosen or is_main_county(row):
                chosen[key] = row

    return [
        {
            "name": row["CITY"],
            "state": row["STATE_CODE"],
            "latitude": row["LATITUDE"],
            "longitude": row["LONGITUDE"],
        }
        for row in chosen.values()
    ]


def is_main_county(row: dict) -> bool:
    city, county = row["CITY"], row["COUNTY"]
    main = MAIN_COUNTY.get((city, row["STATE_CODE"]))
    return county == main if main else county == city


def read_prices(path: Path) -> list[dict]:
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
            opis_id = row["OPIS Truckstop ID"]
            price = Decimal(row["Retail Price"]).quantize(Decimal("0.001"))
            if opis_id in stations and stations[opis_id]["price"] <= price:
                continue
            stations[opis_id] = {
                "opis_id": opis_id,
                "name": row["Truckstop Name"].strip(),
                "address": row["Address"].strip(),
                "city": row["City"].strip(),
                "state": row["State"],
                "price": price,
            }
    return list(stations.values())
