"""Reads and writes the City table."""

from __future__ import annotations

from trips.domain.entities import Place
from trips.models import City


SHORT_FORMS = {"st": "saint", "ft": "fort", "mt": "mount"}


def search_name(city: str) -> str:
    """The form city names are stored and looked up in.

    "St. Louis" and "Saint Louis" both become "saintlouis".
    """
    words = city.lower().replace(".", "").replace("'", "").replace("-", " ").split()
    return "".join(SHORT_FORMS.get(word, word) for word in words)


class CityRepository:
    def find(self, name: str, state: str) -> Place | None:
        city = City.objects.filter(search_name=search_name(name), state=state).first()
        if city is None:
            return None
        return Place(str(city), city.latitude, city.longitude)

    def replace_all(self, rows: list[dict]) -> int:
        """Swap the whole table for these rows. The stations go too, as they need a city."""
        City.objects.all().delete()
        cities = City.objects.bulk_create(
            City(
                search_name=search_name(row["name"]),
                name=row["name"],
                state=row["state"],
                latitude=row["latitude"],
                longitude=row["longitude"],
            )
            for row in rows
        )
        return len(cities)
