from unittest import TestCase
from unittest.mock import Mock, patch

import requests

from trips.clients.nominatim import NominatimClient
from trips.domain.entities import Place
from trips.domain.errors import ServiceUnavailable


@patch("trips.clients.nominatim.requests.get")
class NominatimClientTests(TestCase):
    def setUp(self) -> None:
        self.client = NominatimClient("https://nominatim.test", "tests", timeout=1)

    def test_looks_in_the_usa_only(self, get) -> None:
        get.return_value.json.return_value = [
            {"display_name": "1 Main St, Reno", "lat": "39.5", "lon": "-119.8"}
        ]

        place = self.client.find("1 Main St, Reno, NV")

        self.assertEqual(place, Place("1 Main St, Reno", 39.5, -119.8))
        self.assertEqual(get.call_args.kwargs["params"]["countrycodes"], "us")

    def test_nothing_found(self, get) -> None:
        get.return_value.json.return_value = []

        self.assertIsNone(self.client.find("Lagos, Nigeria"))

    def test_service_down_or_refusing(self, get) -> None:
        refused = Mock(raise_for_status=Mock(side_effect=requests.HTTPError()))
        for outcome in [requests.Timeout(), requests.ConnectionError(), refused]:
            get.side_effect = [outcome]
            with self.subTest(outcome), self.assertLogs("trips.clients.nominatim"):
                with self.assertRaises(ServiceUnavailable):
                    self.client.find("somewhere")
