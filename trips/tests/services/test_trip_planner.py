from unittest import TestCase
from unittest.mock import Mock

from django.core.cache.backends.locmem import LocMemCache

from trips.domain.entities import FuelStop, Place, Trip
from trips.domain.errors import PlaceNotFound, ServiceUnavailable
from trips.services.cached_trip_planner import CachedTripPlanner
from trips.services.trip_planner import TripPlanner
from trips.tests.helpers import option, route_through


DALLAS = Place("Dallas, TX", 32.79, -96.80)
CHICAGO = Place("Chicago, IL", 41.89, -87.62)


class TripPlannerTests(TestCase):
    def setUp(self) -> None:
        self.route = route_through((41.89, -87.62), (32.79, -96.80), steps=8000)
        self.stops = [FuelStop(option(0, 3.0), 40.0), FuelStop(option(400, 2.5), 39.0)]
        self.places = Mock(find=Mock(side_effect=[CHICAGO, DALLAS]))
        self.router = Mock(get_route=Mock(return_value=self.route))
        self.optimiser = Mock(choose_stops=Mock(return_value=self.stops))
        self.planner = TripPlanner(self.places, self.router, Mock(), self.optimiser)

    def test_puts_the_steps_together(self) -> None:
        trip = self.planner.plan("Chicago, IL", "Dallas, TX")

        self.router.get_route.assert_called_once_with(CHICAGO, DALLAS)
        self.assertEqual((trip.start, trip.finish, trip.stops), (CHICAGO, DALLAS, self.stops))
        self.assertEqual(trip.miles, self.route.miles)
        self.assertEqual((trip.total_gallons, trip.total_cost), (79.0, 217.5))

    def test_the_line_is_thinned_but_keeps_its_ends(self) -> None:
        line = self.planner.plan("Chicago, IL", "Dallas, TX").line

        self.assertLessEqual(len(line), 3001)
        self.assertEqual((line[0], line[-1]), ([-87.62, 41.89], [-96.80, 32.79]))

    def test_same_place_twice(self) -> None:
        self.places.find.side_effect = [DALLAS, DALLAS]

        with self.assertRaises(PlaceNotFound):
            self.planner.plan("Dallas, TX", "dallas, texas")
        self.router.get_route.assert_not_called()


class CachedTripPlannerTests(TestCase):
    def setUp(self) -> None:
        self.trip = Trip(CHICAGO, DALLAS, miles=950, hours=15, stops=[], line=[])
        self.inner = Mock(plan=Mock(return_value=self.trip))
        cache = LocMemCache(self.id(), {})
        self.addCleanup(cache.clear)
        self.planner = CachedTripPlanner(self.inner, cache, seconds=60)

    def test_the_same_trip_is_planned_once(self) -> None:
        self.assertEqual(self.planner.plan("Chicago, IL", "Dallas, TX"), self.trip)
        self.assertEqual(self.planner.plan("chicago, il", "DALLAS, TX"), self.trip)

        self.inner.plan.assert_called_once_with("Chicago, IL", "Dallas, TX")

    def test_a_failure_is_not_remembered(self) -> None:
        self.inner.plan.side_effect = [ServiceUnavailable("down"), self.trip]

        with self.assertRaises(ServiceUnavailable):
            self.planner.plan("Chicago, IL", "Dallas, TX")
        self.assertEqual(self.planner.plan("Chicago, IL", "Dallas, TX"), self.trip)
