from unittest.mock import patch

import requests
from django.core.cache import cache
from django.test import TestCase

from trips.models import City, Station

from .helpers import forget_stations, osrm_reply


WICHITA = (37.69, -97.34)
KANSAS_CITY = (39.10, -94.60)
CHICAGO = (41.89, -87.62)


@patch("trips.osrm.requests.get")
class TripTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        prices = {"Wichita": 3.40, "Kansas City": 3.00, "Chicago": 3.90}
        places = {
            "Wichita": ("KS", WICHITA),
            "Kansas City": ("MO", KANSAS_CITY),
            "Chicago": ("IL", CHICAGO),
        }
        for number, (name, (state, (latitude, longitude))) in enumerate(places.items(), start=1):
            city = City.objects.create(
                search_name=name.lower().replace(" ", ""),
                name=name,
                state=state,
                latitude=latitude,
                longitude=longitude,
            )
            Station.objects.create(
                opis_id=number, name=f"{name} STOP", address="", city=city, price=prices[name]
            )

    def setUp(self) -> None:
        for reset in (cache.clear, forget_stations):
            reset()
            self.addCleanup(reset)

    def ask(self, start="Wichita, KS", finish="Chicago, IL", url="/api/route/"):
        return self.client.get(url, {"start": start, "finish": finish})

    def test_returns_the_route_stops_and_total(self, get) -> None:
        get.return_value = osrm_reply(WICHITA, KANSAS_CITY, CHICAGO)

        response = self.ask()
        trip = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [stop["name"] for stop in trip["fuel_stops"]], ["Wichita STOP", "Kansas City STOP"]
        )
        self.assertEqual(trip["route"]["type"], "LineString")
        self.assertEqual(trip["route"]["coordinates"][0], [-97.34, 37.69])
        self.assertAlmostEqual(trip["total_gallons"], trip["distance_miles"] / 10, delta=0.01)
        self.assertAlmostEqual(
            trip["total_fuel_cost"], sum(stop["cost"] for stop in trip["fuel_stops"])
        )
        for stop in trip["fuel_stops"]:
            self.assertEqual(stop["cost"], round(stop["gallons"] * stop["price_per_gallon"], 2))

    def test_one_routing_call_then_none(self, get) -> None:
        get.return_value = osrm_reply(WICHITA, KANSAS_CITY)

        first = self.ask(finish="Kansas City, MO")
        second = self.ask(finish="kansas city, mo")
        self.ask(finish="Kansas City, MO", url="/")

        self.assertEqual(get.call_count, 1)
        self.assertEqual(first.json()["fuel_stops"], second.json()["fuel_stops"])

    def test_the_map_link_opens_the_same_trip(self, get) -> None:
        get.return_value = osrm_reply(WICHITA, KANSAS_CITY, CHICAGO)

        page = self.client.get(self.ask().json()["map_url"])

        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.context["trip"]["finish"]["name"], "Chicago, IL")
        for name in ["Wichita STOP", "Kansas City STOP"]:
            self.assertContains(page, name)

    def test_the_line_is_thinned_but_keeps_its_ends(self, get) -> None:
        get.return_value = osrm_reply(*[WICHITA, CHICAGO] * 40)

        line = self.ask().json()["route"]["coordinates"]

        self.assertLessEqual(len(line), 3001)
        self.assertEqual((line[0], line[-1]), ([-97.34, 37.69], [-87.62, 41.89]))

    def test_bad_requests(self, get) -> None:
        self.assertIn("finish", self.client.get("/api/route/", {"start": "Wichita, KS"}).json())
        self.assertEqual(self.ask(start="").status_code, 400)
        self.assertEqual(self.ask(finish="wichita, kansas").status_code, 400)

        with patch("trips.places.requests.get") as lookup:
            lookup.return_value.json.return_value = []
            response = self.ask(finish="London, UK")
        self.assertEqual(response.status_code, 400)
        self.assertIn('Could not find "London, UK"', response.json()["detail"])
        get.assert_not_called()

    def test_no_road_between_the_two(self, get) -> None:
        get.return_value.json.return_value = {"code": "NoRoute"}

        self.assertEqual(self.ask().status_code, 422)

    def test_routing_service_down_is_not_remembered(self, get) -> None:
        get.side_effect = requests.Timeout()
        response = self.ask()
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json(), {"detail": "The routing service is not responding."})
        self.assertContains(
            self.ask(url="/"), "The routing service is not responding.", status_code=502
        )

        get.side_effect = None
        get.return_value = osrm_reply(WICHITA, CHICAGO)
        self.assertEqual(self.ask().status_code, 200)

    def test_the_page_lets_map_tiles_see_where_they_are_used(self, get) -> None:
        # OpenStreetMap blocks sites that hide the referrer.
        page = self.client.get("/")

        self.assertEqual(page["Referrer-Policy"], "strict-origin-when-cross-origin")
