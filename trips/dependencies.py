"""Builds the services and hands each one what it needs.

This is the only place that reads the app's settings or decides which client and
repository a service gets. To swap one, change it here.
"""

from __future__ import annotations

from functools import lru_cache

from django.conf import settings
from django.core.cache import cache

from .clients.nominatim import NominatimClient
from .clients.osrm import OsrmClient
from .domain.entities import Vehicle
from .repositories.cities import CityRepository
from .repositories.stations import StationRepository
from .services.cached_trip_planner import CachedTripPlanner
from .services.fuel_data_importer import FuelDataImporter
from .services.fuel_optimiser import FuelOptimiser
from .services.place_finder import PlaceFinder
from .services.station_finder import StationFinder
from .services.trip_planner import TripPlanner


@lru_cache
def get_trip_planner() -> CachedTripPlanner:
    """One planner for the whole process, so the stations are only read once."""
    vehicle = Vehicle(settings.TANK_RANGE_MILES, settings.MILES_PER_GALLON)

    planner = TripPlanner(
        places=PlaceFinder(
            cities=CityRepository(),
            geocoder=NominatimClient(
                settings.NOMINATIM_URL, settings.USER_AGENT, settings.REQUEST_TIMEOUT_SECONDS
            ),
        ),
        router=OsrmClient(settings.OSRM_URL, settings.USER_AGENT, settings.REQUEST_TIMEOUT_SECONDS),
        stations=StationFinder(
            StationRepository(), vehicle, settings.CORRIDOR_MILES, settings.START_RADIUS_MILES
        ),
        optimiser=FuelOptimiser(vehicle, settings.START_RADIUS_MILES, settings.COST_OF_STOPPING),
    )
    return CachedTripPlanner(planner, cache, settings.TRIP_CACHE_SECONDS)


def get_fuel_data_importer() -> FuelDataImporter:
    return FuelDataImporter(CityRepository(), StationRepository())
