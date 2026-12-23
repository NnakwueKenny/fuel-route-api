from unittest.mock import Mock, patch

import requests
from django.test import TestCase

from trips.errors import PlaceNotFound, ServiceUnavailable
from trips.models import City
from trips.places import find_place


@patch("trips.places.requests.get")
class FindPlaceTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        City.objects.create(
            search_name="saintlouis",
            name="Saint Louis",
            state="MO",
            latitude=38.64,
            longitude=-90.32,
        )

    def test_cities_are_found_without_an_api_call(self, get) -> None:
        for text in ["St. Louis, MO", "saint louis, mo", "St Louis,Missouri", "  St. Louis ,  MO "]:
            with self.subTest(text):
                self.assertEqual(find_place(text).name, "Saint Louis, MO")
        get.assert_not_called()

    def test_an_address_is_looked_up_in_the_usa_only(self, get) -> None:
        get.return_value.json.return_value = [
            {"display_name": "1 Main St, Reno", "lat": "39.5", "lon": "-119.8"}
        ]

        place = find_place("1 Main St, Reno, NV")

        self.assertEqual((place.latitude, place.longitude), (39.5, -119.8))
        self.assertEqual(get.call_args.kwargs["params"]["countrycodes"], "us")

    def test_a_place_outside_the_usa_is_not_found(self, get) -> None:
        get.return_value.json.return_value = []

        with self.assertRaisesMessage(PlaceNotFound, 'Could not find "Lagos, Nigeria" in the USA'):
            find_place("Lagos, Nigeria")

    def test_lookup_service_down(self, get) -> None:
        for failure in [requests.Timeout(), requests.ConnectionError()]:
            get.side_effect = failure
            with self.subTest(failure), self.assertRaises(ServiceUnavailable):
                find_place("somewhere")

    def test_lookup_service_refuses(self, get) -> None:
        get.return_value = Mock(raise_for_status=Mock(side_effect=requests.HTTPError()))

        with self.assertRaises(ServiceUnavailable):
            find_place("somewhere")
