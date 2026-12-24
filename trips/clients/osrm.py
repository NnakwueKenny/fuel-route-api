"""Talks to OSRM, the routing service."""

from __future__ import annotations

import logging

import requests

from trips.domain.entities import Place, Route
from trips.domain.errors import NoRoute, ServiceUnavailable
from trips.domain.geo import METRES_PER_MILE


logger = logging.getLogger(__name__)


class OsrmClient:
    def __init__(self, url: str, user_agent: str, timeout: int) -> None:
        self.url = url
        self.user_agent = user_agent
        self.timeout = timeout

    def get_route(self, start: Place, finish: Place) -> Route:
        """Ask for the drive. This is the one routing call a trip needs."""
        points = f"{start.longitude},{start.latitude};{finish.longitude},{finish.latitude}"
        try:
            response = requests.get(
                f"{self.url}/{points}",
                # The default "simplified" line is drawn for a zoomed-out map on a long
                # trip, so it is too rough to match stations against.
                params={"overview": "full", "geometries": "geojson"},
                headers={"User-Agent": self.user_agent},
                timeout=self.timeout,
            )
            answer = response.json()
        except requests.RequestException as exc:
            logger.warning("OSRM request failed: %s", exc)
            raise ServiceUnavailable("The routing service is not responding.") from exc

        if answer.get("code") in ("NoRoute", "NoSegment"):
            raise NoRoute("There is no road between these two places.")
        if answer.get("code") != "Ok":
            logger.warning("OSRM answered with code %s", answer.get("code"))
            raise ServiceUnavailable("The routing service could not answer.")

        route = answer["routes"][0]
        return Route(
            miles=route["distance"] / METRES_PER_MILE,
            hours=route["duration"] / 3600,
            line=route["geometry"]["coordinates"],
        )
