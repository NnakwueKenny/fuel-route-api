from unittest.mock import patch

import requests

from trips.tests.base import CHICAGO, KANSAS_CITY, WICHITA, TripTestCase
from trips.tests.helpers import osrm_reply


@patch("trips.clients.osrm.requests.get")
class MapPageTests(TripTestCase):
    def open(self, start="Wichita, KS", finish="Chicago, IL"):
        return self.client.get("/", {"start": start, "finish": finish})

    def test_starts_with_an_empty_form(self, get) -> None:
        page = self.client.get("/")

        self.assertContains(page, "Enter two places in the USA")
        get.assert_not_called()

    def test_shows_every_stop(self, get) -> None:
        get.return_value = osrm_reply(WICHITA, KANSAS_CITY, CHICAGO)

        page = self.open()

        for name in ["Wichita STOP", "Kansas City STOP"]:
            self.assertContains(page, name)

    def test_shows_what_went_wrong(self, get) -> None:
        self.assertContains(self.open(finish=""), "Enter both", status_code=400)

        get.side_effect = requests.Timeout()
        with self.assertLogs("trips.clients.osrm"):
            page = self.open()
        self.assertContains(page, "The routing service is not responding.", status_code=502)

    def test_lets_map_tiles_see_where_they_are_used(self, get) -> None:
        # OpenStreetMap blocks sites that hide the referrer.
        page = self.client.get("/")

        self.assertEqual(page["Referrer-Policy"], "strict-origin-when-cross-origin")
