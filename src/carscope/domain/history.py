"""How the market moves: depreciation by age, time on the market, price index.

Pure functions over plain numbers; ``storage.history`` supplies the rows.
"""

from __future__ import annotations

import itertools
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import NamedTuple

from carscope.domain.stats import percentile

MIN_YEAR_ADS = 5
MIN_YEARS = 5
# Below this many ads at risk one sale moves the curve too much.
MIN_AT_RISK = 30


class YearPrice(NamedTuple):
    year: int
    median_usd: int
    ads: int


def price_by_year(cars: Iterable[tuple[int, int]]) -> list[YearPrice]:
    """Median price per model year from (year, price) pairs; thin years are left out."""
    groups: dict[int, list[int]] = {}
    for year, price in cars:
        groups.setdefault(year, []).append(price)
    return [
        YearPrice(year, round(percentile(sorted(prices), 0.5) or 0), len(prices))
        for year, prices in sorted(groups.items())
        if len(prices) >= MIN_YEAR_ADS
    ]


def yearly_loss(curve: Sequence[YearPrice]) -> float | None:
    """Share of the price a car loses with each year of age, from a log-linear fit.

    It compares cars of different model years on sale today. It is not the history of one
    car: newer generations and trims are part of the difference.
    """
    if len(curve) < MIN_YEARS:
        return None
    weight = sum(point.ads for point in curve)
    mean_x = sum(point.ads * point.year for point in curve) / weight
    mean_y = sum(point.ads * math.log(point.median_usd) for point in curve) / weight
    spread = sum(point.ads * (point.year - mean_x) ** 2 for point in curve)
    slope = (
        sum(
            point.ads * (point.year - mean_x) * (math.log(point.median_usd) - mean_y)
            for point in curve
        )
        / spread
    )
    return 1 - math.exp(-slope)


class AdSpan(NamedTuple):
    """Days since posting when we first and last saw an ad, and whether it has gone."""

    entered: float
    left: float
    gone: bool


def survival_curve(spans: Iterable[AdSpan], max_days: int = 120) -> list[float]:
    """Share of ads still on sale N days after posting (Kaplan-Meier with delayed entry).

    Most ads are still active, and many were posted long before the first crawl. Averaging
    the finished ones alone would count only fast sales. Here every ad counts towards the
    risk only for the days on which it was really watched.
    """
    starts: Counter[int] = Counter()
    ends: Counter[int] = Counter()
    events: Counter[int] = Counter()
    for span in spans:
        # A crawl sees a new ad within a day of posting, so count it from day 0.
        first = 0 if span.entered < 1 else math.ceil(span.entered)
        last = math.floor(span.left)
        if span.gone:
            last = max(last, first)
            events[last] += 1
        elif last <= first:
            continue
        else:
            last -= 1  # the last day it was seen is not a full day survived
        starts[first] += 1
        ends[last + 1] += 1
    curve = [1.0]
    at_risk = 0
    for day in range(max_days):
        at_risk += starts[day] - ends[day]
        if at_risk < MIN_AT_RISK:
            break
        curve.append(curve[-1] * (1 - events[day] / at_risk))
    return curve


def median_days(curve: Sequence[float]) -> int | None:
    return next((day for day, share in enumerate(curve) if share <= 0.5), None)


Cell = tuple[str, str, int]  # make, model, model year


def price_index(weeks: Sequence[Mapping[Cell, tuple[float, int]]]) -> list[float]:
    """Market price level per week, the first week being 100.

    Each step compares only the same model and year in two neighbouring weeks, weighted by
    ads. A plain median would "rise" whenever more new cars happened to be on sale.
    """
    levels = [100.0] if weeks else []
    for before, after in itertools.pairwise(weeks):
        total = weight = 0.0
        for cell in before.keys() & after.keys():
            (old, old_ads), (new, new_ads) = before[cell], after[cell]
            ads = min(old_ads, new_ads)
            total += ads * math.log(new / old)
            weight += ads
        levels.append(levels[-1] * math.exp(total / weight) if weight else levels[-1])
    return levels
