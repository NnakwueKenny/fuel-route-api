"""Talks to Nominatim, the address lookup service."""

from __future__ import annotations

import logging

import requests

from trips.domain.entities import Place
from trips.domain.errors import ServiceUnavailable


logger = logging.getLogger(__name__)


class NominatimClient:
    def __init__(self, url: str, user_agent: str, timeout: int) -> None:
        self.url = url
        self.user_agent = user_agent
        self.timeout = timeout

    def find(self, text: str) -> Place | None:
        """The best match for an address in the USA, or None."""
        try:
            response = requests.get(
                self.url,
                params={"q": text, "format": "jsonv2", "countrycodes": "us", "limit": 1},
                headers={"User-Agent": self.user_agent},
                timeout=self.timeout,
            )
            response.raise_for_status()
            matches = response.json()
        except requests.RequestException as exc:
            logger.warning("Nominatim lookup failed: %s", exc)
            raise ServiceUnavailable("The address lookup service is not responding.") from exc

        if not matches:
            return None
        match = matches[0]
        return Place(match["display_name"], float(match["lat"]), float(match["lon"]))
