"""Remembers finished trips, so asking again costs no outside call."""

from __future__ import annotations

from urllib.parse import quote

from django.core.cache import BaseCache

from trips.domain.entities import Trip

from .trip_planner import TripPlanner


class CachedTripPlanner:
    """Used in place of a TripPlanner. It has the same `plan` method."""

    def __init__(self, planner: TripPlanner, cache: BaseCache, seconds: int) -> None:
        self.planner = planner
        self.cache = cache
        self.seconds = seconds

    def plan(self, start_text: str, finish_text: str) -> Trip:
        key = quote(f"trip:{start_text}|{finish_text}".lower())
        trip = self.cache.get(key)
        if trip is None:
            trip = self.planner.plan(start_text, finish_text)
            self.cache.set(key, trip, self.seconds)
        return trip
