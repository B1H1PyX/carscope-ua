"""Market aggregates computed from listings (pure functions, no I/O)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol, TypeVar

from carscope.domain.stats import summary, trim_outliers

# Daily currency moves stay below this share of the price.
RATE_NOISE = 0.015


class Priced(Protocol):
    @property
    def price_usd(self) -> int | None: ...


T = TypeVar("T", bound=Priced)


class PricedCar(Protocol):
    @property
    def source(self) -> str: ...
    @property
    def make_slug(self) -> str: ...
    @property
    def model_slug(self) -> str: ...
    @property
    def year(self) -> int | None: ...
    @property
    def mileage_km(self) -> int | None: ...
    @property
    def city(self) -> str | None: ...
    @property
    def price_usd(self) -> int | None: ...


@dataclass(frozen=True, slots=True)
class Group:
    key: str
    count: int
    median_usd: float | None
    p25_usd: float | None
    p75_usd: float | None


def group_prices(
    cars: Iterable[T], key: Callable[[T], str | None], min_count: int = 1
) -> list[Group]:
    """Median price and 25-75% band per group, biggest groups first."""
    buckets: dict[str, list[float]] = defaultdict(list)
    counts: dict[str, int] = defaultdict(int)
    for car in cars:
        group = key(car)
        if group is None:
            continue
        counts[group] += 1
        if car.price_usd:
            buckets[group].append(float(car.price_usd))
    result = []
    for group, count in counts.items():
        if count < min_count:
            continue
        stats = summary(trim_outliers(buckets.get(group, [])))
        result.append(
            Group(
                key=group,
                count=count,
                median_usd=_maybe_round(stats["median"]),
                p25_usd=_maybe_round(stats["p25"]),
                p75_usd=_maybe_round(stats["p75"]),
            )
        )
    return sorted(result, key=lambda item: (-item.count, item.key))


def fingerprint(car: PricedCar) -> tuple[str, str, int | None, int | None, str | None] | None:
    """Coarse identity of a physical car, used to spot one car posted on both sites.

    Mileage is rounded to 5 000 km because sellers round it differently per site.
    """
    if car.year is None or car.mileage_km is None or not car.city:
        return None
    return (car.make_slug, car.model_slug, car.year, car.mileage_km // 5000, car.city.lower())


def cross_posted(cars: Sequence[PricedCar], price_tolerance: float = 0.05) -> set[int]:
    """Indexes of cars that very likely appear on both marketplaces.

    Same fingerprint, different source, prices within ``price_tolerance``.
    """
    by_print: dict[tuple[object, ...], list[int]] = defaultdict(list)
    for index, car in enumerate(cars):
        print_ = fingerprint(car)
        if print_ is not None and car.price_usd:
            by_print[print_].append(index)
    flagged: set[int] = set()
    for indexes in by_print.values():
        if len(indexes) < 2:
            continue
        for position, first in enumerate(indexes):
            for second in indexes[position + 1 :]:
                a, b = cars[first], cars[second]
                if a.source == b.source:
                    continue
                price_a, price_b = a.price_usd or 0, b.price_usd or 0
                if abs(price_a - price_b) <= price_tolerance * max(price_a, price_b):
                    flagged.update((first, second))
    return flagged


def is_price_change(previous: int | None, current: int | None) -> bool:
    """Whether the seller changed the price, as opposed to the exchange rate moving it.

    A price set in UAH or EUR gets a slightly different USD value every day. Sellers who
    price in dollars use round numbers, so a small move counts only between round prices.
    """
    if previous == current:
        return False
    if not previous or not current:
        return True
    if abs(current - previous) / previous >= RATE_NOISE:
        return True
    return previous % 10 == 0 and current % 10 == 0


def seller_prices(prices: Sequence[int | None]) -> list[int | None]:
    """Price history without exchange-rate noise: the first price and each real change."""
    kept: list[int | None] = []
    for price in prices:
        if not kept or is_price_change(kept[-1], price):
            kept.append(price)
    return kept


def price_drop(prices: Sequence[int | None]) -> int | None:
    """USD the seller has cut since we first saw the ad (positive = cheaper now)."""
    known = [price for price in prices if price]
    if len(known) < 2:
        return None
    drop = max(known) - known[-1]
    return drop if drop > 0 else None


def _maybe_round(value: float | int | None) -> float | None:
    return round(float(value), -1) if value is not None else None
