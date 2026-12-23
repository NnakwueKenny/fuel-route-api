"""Turn what the user typed into a point on the map."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import requests
from django.conf import settings

from .errors import PlaceNotFound, ServiceUnavailable
from .models import City


logger = logging.getLogger(__name__)

STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "district of columbia": "DC",
    "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID", "illinois": "IL",
    "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI",
    "minnesota": "MN", "mississippi": "MS", "missouri": "MO", "montana": "MT",
    "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ",
    "new mexico": "NM", "new york": "NY", "north carolina": "NC", "north dakota": "ND",
    "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN",
    "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA",
    "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
}  # fmt: skip

SHORT_FORMS = {"st": "saint", "ft": "fort", "mt": "mount"}


@dataclass(frozen=True)
class Place:
    name: str
    latitude: float
    longitude: float


def search_name(city: str) -> str:
    """The form city names are stored and looked up in.

    "St. Louis" and "Saint Louis" both become "saintlouis".
    """
    words = city.lower().replace(".", "").replace("'", "").replace("-", " ").split()
    return "".join(SHORT_FORMS.get(word, word) for word in words)


def find_place(text: str) -> Place:
    """Turn "Dallas, TX" into a Place.

    Cities come from our own table, so they cost no API call. Anything else,
    such as a street address, is looked up with Nominatim.
    """
    return find_city(text) or geocode(text)


def find_city(text: str) -> Place | None:
    name, _, state = text.rpartition(",")
    state = state.strip()
    state = STATES.get(state.lower(), state.upper())
    city = City.objects.filter(search_name=search_name(name), state=state).first()
    if city is None:
        return None
    return Place(str(city), city.latitude, city.longitude)


def geocode(text: str) -> Place:
    try:
        response = requests.get(
            settings.NOMINATIM_URL,
            params={"q": text, "format": "jsonv2", "countrycodes": "us", "limit": 1},
            headers={"User-Agent": settings.USER_AGENT},
            timeout=settings.REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        matches = response.json()
    except requests.RequestException as exc:
        logger.warning("Nominatim lookup failed: %s", exc)
        raise ServiceUnavailable("The address lookup service is not responding.") from exc

    if not matches:
        raise PlaceNotFound(
            f'Could not find "{text}" in the USA. Try a city and state, like "Dallas, TX".'
        )
    match = matches[0]
    return Place(match["display_name"], float(match["lat"]), float(match["lon"]))
