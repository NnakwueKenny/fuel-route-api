from unittest.mock import patch

import requests

from trips.tests.base import CHICAGO, KANSAS_CITY, WICHITA, TripTestCase
from trips.tests.helpers import osrm_reply


@patch("trips.clients.osrm.requests.get")
class TripViewTests(TripTestCase):
    def ask(self, start="Wichita, KS", finish="Chicago, IL"):
        return self.client.get("/api/route/", {"start": start, "finish": finish})

    def test_returns_the_route_stops_and_total(self, get) -> None:
        get.return_value = osrm_reply(WICHITA, KANSAS_CITY, CHICAGO)

        response = self.ask()
        trip = response.json()
        stops = trip["fuel_stops"]

        self.assertEqual(response.status_code, 200)
        self.assertEqual([stop["name"] for stop in stops], ["Wichita STOP", "Kansas City STOP"])
        self.assertEqual(trip["route"]["type"], "LineString")
        self.assertEqual(trip["route"]["coordinates"][0], [-97.34, 37.69])
        self.assertAlmostEqual(trip["total_gallons"], trip["distance_miles"] / 10, delta=0.01)
        self.assertAlmostEqual(trip["total_fuel_cost"], sum(stop["cost"] for stop in stops))
        for stop in stops:
            self.assertEqual(stop["cost"], round(stop["gallons"] * stop["price_per_gallon"], 2))

    def test_one_routing_call_then_none(self, get) -> None:
        get.return_value = osrm_reply(WICHITA, KANSAS_CITY)

        first = self.ask(finish="Kansas City, MO")
        second = self.ask(finish="kansas city, mo")

        self.assertEqual(get.call_count, 1)
        self.assertEqual(first.json()["fuel_stops"], second.json()["fuel_stops"])

    def test_the_map_link_opens_the_same_trip(self, get) -> None:
        get.return_value = osrm_reply(WICHITA, KANSAS_CITY, CHICAGO)

        page = self.client.get(self.ask().json()["map_url"])

        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.context["trip"]["finish"]["name"], "Chicago, IL")
        self.assertEqual(get.call_count, 1)

    def test_bad_requests(self, get) -> None:
        self.assertIn("finish", self.client.get("/api/route/", {"start": "Wichita, KS"}).json())
        self.assertEqual(self.ask(start="").status_code, 400)
        self.assertEqual(self.ask(finish="wichita, kansas").status_code, 400)

        with patch("trips.clients.nominatim.requests.get") as lookup:
            lookup.return_value.json.return_value = []
            response = self.ask(finish="London, UK")
        self.assertEqual(response.status_code, 400)
        self.assertIn('Could not find "London, UK"', response.json()["detail"])

    def test_no_road_between_the_two(self, get) -> None:
        get.return_value.json.return_value = {"code": "NoRoute"}

        response = self.ask()

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"], "There is no road between these two places.")

    def test_routing_service_down(self, get) -> None:
        get.side_effect = requests.Timeout()

        with self.assertLogs("trips.clients.osrm"):
            response = self.ask()

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json(), {"detail": "The routing service is not responding."})
