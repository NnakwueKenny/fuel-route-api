"""Reads and writes the Station table."""

from __future__ import annotations

from trips.domain.entities import FuelStation
from trips.models import City, Station

from .cities import search_name


class StationRepository:
    def all(self) -> list[FuelStation]:
        return [
            FuelStation(
                id=station.id,
                name=station.name,
                address=station.address,
                city=station.city.name,
                state=station.city.state,
                latitude=station.city.latitude,
                longitude=station.city.longitude,
                price=float(station.price),
            )
            for station in Station.objects.select_related("city")
        ]

    def replace_all(self, rows: list[dict]) -> list[dict]:
        """Swap the whole table for these rows. Returns the ones whose city we don't have."""
        cities = {(city.search_name, city.state): city for city in City.objects.all()}
        stations, unplaced = [], []
        for row in rows:
            city = cities.get((search_name(row["city"]), row["state"]))
            if city is None:
                unplaced.append(row)
                continue
            stations.append(
                Station(
                    opis_id=row["opis_id"],
                    name=row["name"],
                    address=row["address"],
                    city=city,
                    price=row["price"],
                )
            )

        Station.objects.all().delete()
        Station.objects.bulk_create(stations)
        return unplaced
