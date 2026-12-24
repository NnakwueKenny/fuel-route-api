"""Turns what the user typed into a point on the map."""

from __future__ import annotations

from trips.clients.nominatim import NominatimClient
from trips.domain.entities import Place
from trips.domain.errors import PlaceNotFound
from trips.domain.us_states import STATES
from trips.repositories.cities import CityRepository


class PlaceFinder:
    def __init__(self, cities: CityRepository, geocoder: NominatimClient) -> None:
        self.cities = cities
        self.geocoder = geocoder

    def find(self, text: str) -> Place:
        """Turn "Dallas, TX" into a Place.

        Cities come from our own table, so they cost no API call. Anything else,
        such as a street address, goes to the geocoder.
        """
        place = self._find_city(text) or self.geocoder.find(text)
        if place is None:
            raise PlaceNotFound(
                f'Could not find "{text}" in the USA. Try a city and state, like "Dallas, TX".'
            )
        return place

    def _find_city(self, text: str) -> Place | None:
        name, _, state = text.rpartition(",")
        state = state.strip()
        return self.cities.find(name, STATES.get(state.lower(), state.upper()))
