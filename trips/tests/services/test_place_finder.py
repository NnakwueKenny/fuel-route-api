from unittest import TestCase
from unittest.mock import Mock

from trips.domain.entities import Place
from trips.domain.errors import PlaceNotFound
from trips.services.place_finder import PlaceFinder


DALLAS = Place("Dallas, TX", 32.79, -96.80)


class PlaceFinderTests(TestCase):
    def setUp(self) -> None:
        self.cities = Mock()
        self.geocoder = Mock()
        self.finder = PlaceFinder(self.cities, self.geocoder)

    def test_a_known_city_needs_no_api_call(self) -> None:
        self.cities.find.return_value = DALLAS

        for text in ["Dallas, TX", "Dallas,Texas", "Dallas ,  tx "]:
            with self.subTest(text):
                self.assertEqual(self.finder.find(text), DALLAS)
                name, state = self.cities.find.call_args.args
                self.assertEqual((name.strip(), state), ("Dallas", "TX"))
        self.geocoder.find.assert_not_called()

    def test_anything_else_goes_to_the_geocoder(self) -> None:
        self.cities.find.return_value = None
        self.geocoder.find.return_value = DALLAS

        self.assertEqual(self.finder.find("1500 Marilla St, Dallas"), DALLAS)
        self.geocoder.find.assert_called_once_with("1500 Marilla St, Dallas")

    def test_a_place_nobody_knows(self) -> None:
        self.cities.find.return_value = None
        self.geocoder.find.return_value = None

        with self.assertRaisesRegex(PlaceNotFound, 'Could not find "Lagos, Nigeria" in the USA'):
            self.finder.find("Lagos, Nigeria")
