from itertools import pairwise
from unittest.mock import patch

import requests
from django.test import SimpleTestCase

from trips.errors import NoRoute, ServiceUnavailable
from trips.osrm import Route, get_route
from trips.places import Place

from .helpers import osrm_reply, route_through


DALLAS = Place("Dallas, TX", 32.79, -96.80)
HOUSTON = Place("Houston, TX", 29.77, -95.37)


@patch("trips.osrm.requests.get")
class GetRouteTests(SimpleTestCase):
    def test_reads_distance_time_and_line(self, get) -> None:
        get.return_value = osrm_reply((32.79, -96.80), (29.77, -95.37))

        route = get_route(DALLAS, HOUSTON)

        self.assertAlmostEqual(route.miles, 225, delta=2)
        self.assertAlmostEqual(route.hours, route.miles / 60)
        self.assertEqual(route.line[0], [-96.80, 32.79])
        # OSRM wants longitude first.
        self.assertTrue(get.call_args.args[0].endswith("/-96.8,32.79;-95.37,29.77"))

    def test_no_road(self, get) -> None:
        get.return_value.json.return_value = {"code": "NoRoute"}

        with self.assertRaises(NoRoute):
            get_route(DALLAS, HOUSTON)

    def test_service_down_or_talking_nonsense(self, get) -> None:
        get.side_effect = requests.Timeout()
        with self.assertRaises(ServiceUnavailable):
            get_route(DALLAS, HOUSTON)

        get.side_effect = None
        get.return_value.json.side_effect = requests.JSONDecodeError("not json", "", 0)
        with self.assertRaises(ServiceUnavailable):
            get_route(DALLAS, HOUSTON)


class MilepostTests(SimpleTestCase):
    def test_one_a_mile_even_where_the_line_has_few_points(self) -> None:
        route = route_through((40.0, -100.0), (40.0, -90.0), steps=3)

        miles = [mile for mile, _, _ in route.mileposts()]

        self.assertEqual(miles[0], 0)
        self.assertAlmostEqual(miles[-1], route.miles)
        self.assertLessEqual(max(b - a for a, b in pairwise(miles)), 1.001)

    def test_ends_at_the_distance_osrm_gave(self) -> None:
        line = route_through((40.0, -100.0), (40.0, -99.0)).line

        posts = list(Route(miles=60, hours=1, line=line).mileposts())

        self.assertEqual(posts[-1], (60, 40.0, -99.0))
