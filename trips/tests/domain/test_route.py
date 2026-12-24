from itertools import pairwise
from unittest import TestCase

from trips.domain.entities import Route
from trips.tests.helpers import route_through


class MilepostTests(TestCase):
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
