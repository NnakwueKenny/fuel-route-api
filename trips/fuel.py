"""Decide where to fill up, and how much to buy each time."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from math import ceil, inf

from django.conf import settings

from .stations import FuelOption


@dataclass(frozen=True)
class Purchase:
    option: FuelOption
    gallons: float

    @property
    def cost(self) -> float:
        return round(self.gallons * self.option.price, 2)


def plan_purchases(options: list[FuelOption], trip_miles: float) -> list[Purchase]:
    """Choose where to buy fuel, and how much, for the least money.

    Fuel is counted in whole miles of driving. Working from the start, we keep
    `cheapest`, where cheapest[f] is the least it can cost to be at this point
    of the road with f miles of fuel in the tank. Each station either improves
    some of those figures or is driven past. The cheapest way to arrive at the
    finish is then followed backwards to see which stops it used.

    Every station within START_RADIUS_MILES counts as being at the start, where
    the tank is empty. So the first purchase pays for the first mile as well.
    """
    stops = cheapest_at_each_mile(options)
    positions = [*stops, ceil(trip_miles)]
    gaps = [there - here for here, there in pairwise(positions)]

    # One mile is held back because station positions are rounded.
    tank = settings.TANK_RANGE_MILES - 1

    cheapest = [0] + [inf] * tank
    bought_from = []  # for each stop: fuel level after buying -> level before
    for option, gap in zip(stops.values(), gaps):
        cheapest, before = buy_here(cheapest, option.price / settings.MILES_PER_GALLON)
        bought_from.append(before)
        # Driving on uses up the gap, so levels lower than that can't make it.
        cheapest = cheapest[gap:] + [inf] * gap

    level = cheapest.index(min(cheapest))
    purchases = []
    for option, gap, before in reversed(list(zip(stops.values(), gaps, bought_from))):
        level += gap
        if level in before:
            purchases.append(Purchase(option, (level - before[level]) / settings.MILES_PER_GALLON))
            level = before[level]
    purchases.reverse()

    return settle_rounding(purchases, trip_miles)


def buy_here(cheapest: list[float], price_per_mile: float) -> tuple[list[float], dict[int, int]]:
    """The cheapest cost of each fuel level once this station is an option."""
    after = list(cheapest)
    before = {}
    best_start, best_level = inf, None
    for level, cost in enumerate(cheapest):
        if best_level is not None:
            cost_if_bought = best_start + level * price_per_mile + settings.COST_OF_STOPPING
            if cost_if_bought < cost:
                after[level] = cost_if_bought
                before[level] = best_level
        # The best level to buy up from is the one with the lowest cost once the
        # fuel already in the tank is valued at this station's price.
        if cost - level * price_per_mile < best_start:
            best_start, best_level = cost - level * price_per_mile, level
    return after, before


def cheapest_at_each_mile(options: list[FuelOption]) -> dict[int, FuelOption]:
    """{mile: option}, in road order. Only the cheapest at any one mile matters."""
    stops = {}
    for option in options:
        mile = 0 if option.mile <= settings.START_RADIUS_MILES else round(option.mile)
        if mile not in stops or option.price < stops[mile].price:
            stops[mile] = option
    return dict(sorted(stops.items()))


def settle_rounding(purchases: list[Purchase], trip_miles: float) -> list[Purchase]:
    """Take the part-mile we rounded up by off the last purchase."""
    needed = round(trip_miles / settings.MILES_PER_GALLON, 2)
    extra = sum(purchase.gallons for purchase in purchases) - needed
    last = purchases[-1]
    settled = Purchase(last.option, round(last.gallons - extra, 2))
    return [*purchases[:-1], settled]
