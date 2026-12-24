"""Decides where to fill up, and how much to buy each time."""

from __future__ import annotations

from itertools import pairwise
from math import ceil, inf

from trips.domain.entities import FuelOption, FuelStop, Vehicle


class FuelOptimiser:
    def __init__(self, vehicle: Vehicle, start_radius_miles: int, cost_of_stopping: float) -> None:
        self.vehicle = vehicle
        self.start_radius_miles = start_radius_miles
        self.cost_of_stopping = cost_of_stopping

    def choose_stops(self, options: list[FuelOption], trip_miles: float) -> list[FuelStop]:
        """Choose where to buy fuel, and how much, for the least money.

        Fuel is counted in whole miles of driving. Working from the start, we keep
        `cheapest`, where cheapest[f] is the least it can cost to be at this point
        of the road with f miles of fuel in the tank. Each station either improves
        some of those figures or is driven past. The cheapest way to arrive at the
        finish is then followed backwards to see which stops it used.

        Every station within start_radius_miles counts as being at the start, where
        the tank is empty. So the first stop pays for the first mile as well.
        """
        by_mile = self._cheapest_at_each_mile(options)
        positions = [*by_mile, ceil(trip_miles)]
        gaps = [there - here for here, there in pairwise(positions)]

        # One mile is held back because station positions are rounded.
        tank = self.vehicle.range_miles - 1

        cheapest = [0] + [inf] * tank
        bought_from = []  # for each option: fuel level after buying -> level before
        for option, gap in zip(by_mile.values(), gaps):
            cheapest, before = self._buy_here(cheapest, option.price)
            bought_from.append(before)
            # Driving on uses up the gap, so levels lower than that can't make it.
            cheapest = cheapest[gap:] + [inf] * gap

        level = cheapest.index(min(cheapest))
        stops = []
        for option, gap, before in reversed(list(zip(by_mile.values(), gaps, bought_from))):
            level += gap
            if level in before:
                gallons = (level - before[level]) / self.vehicle.miles_per_gallon
                stops.append(FuelStop(option, gallons))
                level = before[level]
        stops.reverse()

        return self._settle_rounding(stops, trip_miles)

    def _buy_here(
        self, cheapest: list[float], price_per_gallon: float
    ) -> tuple[list[float], dict[int, int]]:
        """The cheapest cost of each fuel level once this station is an option."""
        price_per_mile = price_per_gallon / self.vehicle.miles_per_gallon
        after = list(cheapest)
        before = {}
        best_start, best_level = inf, None
        for level, cost in enumerate(cheapest):
            if best_level is not None:
                cost_if_bought = best_start + level * price_per_mile + self.cost_of_stopping
                if cost_if_bought < cost:
                    after[level] = cost_if_bought
                    before[level] = best_level
            # The best level to buy up from is the one with the lowest cost once the
            # fuel already in the tank is valued at this station's price.
            if cost - level * price_per_mile < best_start:
                best_start, best_level = cost - level * price_per_mile, level
        return after, before

    def _cheapest_at_each_mile(self, options: list[FuelOption]) -> dict[int, FuelOption]:
        """{mile: option}, in road order. Only the cheapest at any one mile matters."""
        by_mile = {}
        for option in options:
            mile = 0 if option.mile <= self.start_radius_miles else round(option.mile)
            if mile not in by_mile or option.price < by_mile[mile].price:
                by_mile[mile] = option
        return dict(sorted(by_mile.items()))

    def _settle_rounding(self, stops: list[FuelStop], trip_miles: float) -> list[FuelStop]:
        """Take the part-mile we rounded up by off the last stop."""
        needed = round(trip_miles / self.vehicle.miles_per_gallon, 2)
        extra = sum(stop.gallons for stop in stops) - needed
        last = stops[-1]
        settled = FuelStop(last.option, round(last.gallons - extra, 2))
        return [*stops[:-1], settled]
