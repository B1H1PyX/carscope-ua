from __future__ import annotations

import pytest

from carscope.domain.analytics import cross_posted, group_prices, price_drop, seller_prices
from carscope.domain.listing import Source
from carscope.domain.stats import percentile, summary, trim_outliers
from tests.factories import make_listing

pytestmark = pytest.mark.unit


def test_percentile_and_summary() -> None:
    assert percentile([], 0.5) is None
    assert percentile([1, 2, 3, 4], 0.5) == 2.5
    assert summary([None, 10, 30, 20]) == {"count": 3, "p25": 15.0, "median": 20.0, "p75": 25.0}
    with pytest.raises(ValueError, match="share"):
        percentile([1], 1.5)


def test_trim_outliers_only_for_bigger_samples() -> None:
    assert trim_outliers([1, 1_000_000]) == [1, 1_000_000]
    values = [1.0] + [10_000.0] * 98 + [9_999_999.0]
    trimmed = trim_outliers(values)
    assert min(trimmed) == 10_000 and max(trimmed) == 10_000


def test_group_prices_sorted_by_count() -> None:
    cars = [
        make_listing("1", make="BMW", price_usd=10_000),
        make_listing("2", make="BMW", price_usd=20_000),
        make_listing("3", make="Audi", price_usd=None),
    ]
    groups = group_prices(cars, lambda car: car.make)
    assert [(g.key, g.count, g.median_usd) for g in groups] == [
        ("BMW", 2, 15_000),
        ("Audi", 1, None),
    ]
    assert group_prices(cars, lambda car: car.make, min_count=2)[0].key == "BMW"
    assert group_prices(cars, lambda car: None) == []


def test_cross_posted_needs_other_source_and_close_price() -> None:
    cars = [
        make_listing("1", source=Source.AUTORIA, mileage_km=120_000, price_usd=30_000),
        make_listing("2", source=Source.OLX, mileage_km=121_000, price_usd=29_500),
        make_listing("3", source=Source.OLX, mileage_km=120_000, price_usd=20_000),
        make_listing("4", source=Source.AUTORIA, mileage_km=120_500, price_usd=30_000),
        make_listing("5", source=Source.OLX, city=None),
    ]
    assert cross_posted(cars) == {0, 1, 3}


def test_price_drop() -> None:
    assert price_drop([30_000]) is None
    assert price_drop([30_000, None, 28_500]) == 1_500
    assert price_drop([28_000, 29_000]) is None


def test_seller_prices_drop_exchange_rate_noise() -> None:
    assert seller_prices([2_902, 2_900, 2_899]) == [2_902]
    assert seller_prices([35_000, 34_900]) == [35_000, 34_900]  # small but round: a real cut
    assert seller_prices([2_902, 2_700, 2_703]) == [2_902, 2_700]
    assert seller_prices([None, 5_000, None]) == [None, 5_000, None]
    assert seller_prices([]) == []
