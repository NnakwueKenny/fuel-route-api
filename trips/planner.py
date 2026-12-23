"""Plan a trip from start to finish: the steps in order, and the shape of the answer."""

from __future__ import annotations

from math import ceil
from urllib.parse import quote

from django.conf import settings
from django.core.cache import cache

from .errors import PlaceNotFound
from .fuel import Purchase, plan_purchases
from .osrm import get_route
from .places import Place, find_place
from .stations import fuel_options


# Plenty for a smooth line on a map, without sending every bend in the road.
MAX_LINE_POINTS = 3000


def plan_trip(start_text: str, finish_text: str) -> dict:
    key = quote(f"trip:{start_text}|{finish_text}".lower())
    trip = cache.get(key)
    if trip is None:
        trip = work_out_trip(start_text, finish_text)
        cache.set(key, trip, settings.TRIP_CACHE_SECONDS)
    return trip


def work_out_trip(start_text: str, finish_text: str) -> dict:
    start = find_place(start_text)
    finish = find_place(finish_text)
    if start == finish:
        raise PlaceNotFound("The start and finish are the same place.")

    route = get_route(start, finish)
    purchases = plan_purchases(fuel_options(route), route.miles)

    return {
        "start": describe_place(start),
        "finish": describe_place(finish),
        "distance_miles": round(route.miles, 1),
        "drive_hours": round(route.hours, 1),
        "total_gallons": round(sum(p.gallons for p in purchases), 2),
        "total_fuel_cost": round(sum(p.cost for p in purchases), 2),
        "fuel_stops": [describe_purchase(p) for p in purchases],
        "route": {"type": "LineString", "coordinates": thin_out(route.line)},
    }


def describe_place(place: Place) -> dict:
    return {"name": place.name, "latitude": place.latitude, "longitude": place.longitude}


def describe_purchase(purchase: Purchase) -> dict:
    option = purchase.option
    return {
        "mile": round(option.mile, 1),
        "name": option.name,
        "address": option.address,
        "city": option.city,
        "state": option.state,
        "latitude": option.latitude,
        "longitude": option.longitude,
        "miles_from_road": round(option.miles_from_road, 1),
        "price_per_gallon": option.price,
        "gallons": purchase.gallons,
        "cost": purchase.cost,
        "note": option.note,
    }


def thin_out(line: list[list[float]]) -> list[list[float]]:
    step = ceil(len(line) / MAX_LINE_POINTS)
    thinned = line[::step]
    if thinned[-1] != line[-1]:
        thinned.append(line[-1])
    return thinned
