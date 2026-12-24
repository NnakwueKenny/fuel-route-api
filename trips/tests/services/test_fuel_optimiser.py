import random
from functools import cache
from math import inf
from unittest import TestCase

from trips.services.fuel_optimiser import FuelOptimiser
from trips.tests.helpers import TRUCK, option


def choose_stops(options, trip_miles, cost_of_stopping=5):
    optimiser = FuelOptimiser(TRUCK, start_radius_miles=25, cost_of_stopping=cost_of_stopping)
    return optimiser.choose_stops(options, trip_miles)


def bought(stops):
    return [(stop.option.mile, stop.gallons) for stop in stops]


def total(stops):
    return sum(stop.gallons * stop.option.price for stop in stops)


class FuelOptimiserTests(TestCase):
    def test_short_trip_is_one_stop_at_the_start(self) -> None:
        stops = choose_stops([option(0, 3.00), option(100, 3.10)], 200)

        self.assertEqual(bought(stops), [(0, 20)])
        self.assertEqual(stops[0].cost, 60.00)

    def test_buys_just_enough_to_reach_a_much_cheaper_station(self) -> None:
        stops = choose_stops([option(0, 4.00), option(200, 3.00)], 600)

        self.assertEqual(bought(stops), [(0, 20), (200, 40)])

    def test_fills_up_before_a_dearer_stretch(self) -> None:
        stops = choose_stops([option(0, 3.00), option(400, 4.00)], 800)

        # A full tank is 49.9 gallons: one mile is held back for rounding.
        self.assertEqual(bought(stops), [(0, 49.9), (400, 30.1)])

    def test_does_not_stop_to_save_pennies(self) -> None:
        options = [option(0, 3.00), option(100, 2.99)]

        self.assertEqual(bought(choose_stops(options, 300)), [(0, 30)])
        self.assertEqual(
            bought(choose_stops(options, 300, cost_of_stopping=0)), [(0, 10), (100, 20)]
        )

    def test_first_stop_near_the_start_pays_for_the_first_miles_too(self) -> None:
        stops = choose_stops([option(0, 3.50), option(20, 3.00)], 300)

        self.assertEqual(bought(stops), [(20, 30)])

    def test_gallons_match_the_distance_exactly(self) -> None:
        stops = choose_stops([option(0, 3.00), option(340.4, 2.50)], 700.37)

        self.assertAlmostEqual(sum(stop.gallons for stop in stops), 70.04)

    def test_never_drives_further_than_the_tank_allows(self) -> None:
        rng = random.Random(7)
        for _ in range(100):
            options, trip_miles = random_trip(rng, longest=3000, spacing=60)
            fuel = here = 0
            for stop in choose_stops(options, trip_miles):
                mile = 0 if stop.option.mile <= 25 else stop.option.mile
                fuel -= mile - here
                self.assertGreaterEqual(fuel, -1)
                fuel += stop.gallons * 10
                self.assertLessEqual(fuel, 500)
                here = mile
            self.assertAlmostEqual(fuel, trip_miles - here, delta=0.1)

    def test_matches_a_search_that_tries_everything(self) -> None:
        self.compare_with_brute_force(stop_cost=0)

    def test_matches_a_search_that_tries_everything_with_a_cost_per_stop(self) -> None:
        self.compare_with_brute_force(stop_cost=5)

    def compare_with_brute_force(self, stop_cost) -> None:
        rng = random.Random(42)
        for _ in range(60):
            options, trip_miles = random_trip(rng, longest=2500, spacing=100)
            stops = choose_stops(options, trip_miles, stop_cost)

            expected = brute_force(options, trip_miles, stop_cost)
            self.assertAlmostEqual(total(stops) + stop_cost * len(stops), expected, places=6)


def random_trip(rng, longest, spacing):
    """Stations every so often along a road, on whole miles divisible by 50."""
    trip_miles = rng.randrange(300, longest, 50)
    miles = [0] + [
        m for m in range(50, trip_miles, 50) if rng.random() < 50 / spacing or m % 400 == 0
    ]
    return [option(mile, round(rng.uniform(2.7, 4.2), 3)) for mile in miles], trip_miles


def brute_force(options, trip_miles, stop_cost):
    """Try leaving every station with every fuel level that could make sense.

    The best plan only ever arrives somewhere empty or leaves with a full tank.
    With everything 50 miles apart, that means levels of 0, 50, 100... or
    499, 449, 399... miles.
    """
    levels = {*range(0, 500, 50), *range(49, 500, 50)}

    @cache
    def cheapest_from(index, fuel):
        if index == len(options):
            return 0
        here = options[index]
        next_mile = options[index + 1].mile if index + 1 < len(options) else trip_miles
        gap = next_mile - here.mile
        best = inf
        for level in {fuel, *levels}:
            if level < fuel or level < gap:
                continue
            cost = (level - fuel) / 10 * here.price
            if level > fuel:
                cost += stop_cost
            best = min(best, cost + cheapest_from(index + 1, level - gap))
        return best

    return cheapest_from(0, 0)
