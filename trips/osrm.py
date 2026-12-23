"""Get the drive from OSRM, the routing service."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise

import requests
from django.conf import settings

from .errors import NoRoute, ServiceUnavailable
from .geo import METRES_PER_MILE, miles_between
from .places import Place


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Route:
    miles: float
    hours: float
    line: list[list[float]]  # [longitude, latitude] pairs, the order GeoJSON uses

    def mileposts(self) -> Iterator[tuple[float, float, float]]:
        """Yield (mile, latitude, longitude) at least once a mile along the road."""
        travelled = 0
        legs = []
        for (lng1, lat1), (lng2, lat2) in pairwise(self.line):
            length = miles_between(lat1, lng1, lat2, lng2)
            legs.append((travelled, length, lat1, lng1, lat2, lng2))
            travelled += length

        # The line is slightly shorter than the road it was drawn from, so
        # stretch our measurements to end at the distance OSRM gave.
        scale = self.miles / travelled if travelled else 1

        next_post = 0
        for start, length, lat1, lng1, lat2, lng2 in legs:
            while next_post <= start + length:
                part = (next_post - start) / length if length else 0
                yield (
                    next_post * scale,
                    lat1 + (lat2 - lat1) * part,
                    lng1 + (lng2 - lng1) * part,
                )
                next_post += 1
        yield self.miles, self.line[-1][1], self.line[-1][0]


def get_route(start: Place, finish: Place) -> Route:
    """Ask OSRM for the drive. This is the one routing call a trip needs."""
    points = f"{start.longitude},{start.latitude};{finish.longitude},{finish.latitude}"
    try:
        response = requests.get(
            f"{settings.OSRM_URL}/{points}",
            # The default "simplified" line is drawn for a zoomed-out map on a long
            # trip, so it is too rough to match stations against.
            params={"overview": "full", "geometries": "geojson"},
            headers={"User-Agent": settings.USER_AGENT},
            timeout=settings.REQUEST_TIMEOUT_SECONDS,
        )
        answer = response.json()
    except requests.RequestException as exc:
        logger.warning("OSRM request failed: %s", exc)
        raise ServiceUnavailable("The routing service is not responding.") from exc

    if answer.get("code") in ("NoRoute", "NoSegment"):
        raise NoRoute()
    if answer.get("code") != "Ok":
        logger.warning("OSRM answered with code %s", answer.get("code"))
        raise ServiceUnavailable("The routing service could not answer.")

    route = answer["routes"][0]
    return Route(
        miles=route["distance"] / METRES_PER_MILE,
        hours=route["duration"] / 3600,
        line=route["geometry"]["coordinates"],
    )
