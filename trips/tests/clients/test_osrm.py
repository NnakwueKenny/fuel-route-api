from unittest import TestCase
from unittest.mock import patch

import requests

from trips.clients.osrm import OsrmClient
from trips.domain.entities import Place
from trips.domain.errors import NoRoute, ServiceUnavailable
from trips.tests.helpers import osrm_reply


DALLAS = Place("Dallas, TX", 32.79, -96.80)
HOUSTON = Place("Houston, TX", 29.77, -95.37)


@patch("trips.clients.osrm.requests.get")
class OsrmClientTests(TestCase):
    def setUp(self) -> None:
        self.client = OsrmClient("https://osrm.test", "tests", timeout=1)

    def test_reads_distance_time_and_line(self, get) -> None:
        get.return_value = osrm_reply((32.79, -96.80), (29.77, -95.37))

        route = self.client.get_route(DALLAS, HOUSTON)

        self.assertAlmostEqual(route.miles, 225, delta=2)
        self.assertAlmostEqual(route.hours, route.miles / 60)
        self.assertEqual(route.line[0], [-96.80, 32.79])
        # OSRM wants longitude first.
        self.assertEqual(get.call_args.args[0], "https://osrm.test/-96.8,32.79;-95.37,29.77")

    def test_no_road(self, get) -> None:
        get.return_value.json.return_value = {"code": "NoRoute"}

        with self.assertRaises(NoRoute):
            self.client.get_route(DALLAS, HOUSTON)

    def test_service_down_or_talking_nonsense(self, get) -> None:
        get.side_effect = requests.Timeout()
        with self.assertLogs("trips.clients.osrm"), self.assertRaises(ServiceUnavailable):
            self.client.get_route(DALLAS, HOUSTON)

        get.side_effect = None
        get.return_value.json.side_effect = requests.JSONDecodeError("not json", "", 0)
        with self.assertLogs("trips.clients.osrm"), self.assertRaises(ServiceUnavailable):
            self.client.get_route(DALLAS, HOUSTON)
