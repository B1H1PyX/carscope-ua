from __future__ import annotations

import random
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.orm import Session, sessionmaker

from carscope.domain.history import (
    AdSpan,
    YearPrice,
    median_days,
    price_by_year,
    price_index,
    survival_curve,
    yearly_loss,
)
from carscope.domain.listing import Listing, Source
from carscope.services import market_history
from carscope.services.market_history import build_history
from carscope.storage.history import HistoryRepository
from carscope.storage.repository import ListingRepository
from tests.factories import make_listing

MONDAY = datetime(2026, 11, 2, 9, tzinfo=UTC)


def test_yearly_loss_recovers_a_known_rate() -> None:
    curve = [
        YearPrice(year, round(40_000 * 0.9 ** (2026 - year)), 50) for year in range(2010, 2026)
    ]
    assert yearly_loss(curve) == pytest.approx(0.1, abs=0.001)
    assert yearly_loss(curve[:3]) is None


def test_price_by_year_skips_thin_years() -> None:
    cars = [(2015, 10_000 + i) for i in range(5)] + [(2016, 1)]
    assert price_by_year(cars) == [YearPrice(2015, 10_002, 5)]


def test_survival_is_not_fooled_by_old_and_active_ads() -> None:
    """Ads leave at 5% a day; we watch only 10 days, many ads are older than that."""
    rng = random.Random(1)  # noqa: S311
    spans = []
    for _ in range(40_000):
        posted = rng.uniform(-60, 10)
        life = rng.expovariate(0.05)
        if posted + life < 0:
            continue  # gone before the first crawl, never seen
        entered, end = max(0.0, -posted), 10 - posted
        spans.append(AdSpan(entered, min(life, end), life < end))
    days = median_days(survival_curve(spans))
    assert days is not None
    assert 12 <= days <= 16  # the true median is 13.9
    finished = sorted(span.left for span in spans if span.gone)
    assert len(spans) > 2 * len(finished)


def test_survival_stops_where_data_ends() -> None:
    assert survival_curve([AdSpan(0, 5, False)] * 10) == [1.0]
    assert median_days([1.0, 0.9]) is None


def test_index_compares_like_with_like() -> None:
    cheap, dear = ("kia", "rio", 2015), ("bmw", "x5", 2020)
    weeks = [
        {cheap: (10_000.0, 90), dear: (50_000.0, 10)},
        {cheap: (10_000.0, 10), dear: (50_000.0, 90)},  # only the mix changed
        {cheap: (9_000.0, 10), dear: (45_000.0, 90)},
    ]
    assert price_index(weeks) == pytest.approx([100, 100, 90])
    assert price_index([]) == []


def store(sessions: sessionmaker[Session], listings: list[Listing], at: datetime) -> None:
    with sessions.begin() as session:
        ListingRepository(session).upsert(listings, at)


def sweep(sessions: sessionmaker[Session], listings: list[Listing], at: datetime) -> None:
    with sessions.begin() as session:
        ListingRepository(session).open_sweep("autoria", at)
    store(sessions, listings, at)
    with sessions.begin() as session:
        ListingRepository(session).close_sweep("autoria", at + timedelta(hours=5))


@pytest.mark.integration
def test_week_cells_use_the_price_of_that_week(sessions: sessionmaker[Session]) -> None:
    ads = [make_listing(str(i), price_usd=30_000 + i * 100) for i in range(5)]
    store(sessions, ads, MONDAY)
    cheaper = [make_listing(str(i), price_usd=27_000 + i * 100) for i in range(5)]
    store(sessions, cheaper, MONDAY + timedelta(days=8))
    with sessions() as session:
        history = HistoryRepository(session)
        assert history.week_cells(date(2026, 11, 2)) == {("bmw", "x5", 2018): (30_200.0, 5)}
        assert history.week_cells(date(2026, 11, 9)) == {("bmw", "x5", 2018): (27_200.0, 5)}
        assert history.week_cells(date(2026, 11, 16)) == {}


@pytest.mark.integration
def test_ad_is_gone_only_after_two_sweeps_without_it(sessions: sessionmaker[Session]) -> None:
    stays, leaves = (
        make_listing("1", age=timedelta(days=3)),
        make_listing("2", age=timedelta(days=3)),
    )

    def gone() -> dict[bool, int]:
        with sessions() as session:
            flags = [ad.span.gone for ad in HistoryRepository(session).lived_ads()]
        return {flag: flags.count(flag) for flag in set(flags)}

    sweep(sessions, [stays, leaves], MONDAY)
    assert gone() == {}
    sweep(sessions, [stays], MONDAY + timedelta(days=1))
    assert gone() == {False: 2}
    sweep(sessions, [stays], MONDAY + timedelta(days=2))
    assert gone() == {False: 1, True: 1}


@pytest.mark.integration
def test_posted_date_keeps_the_first_publication(sessions: sessionmaker[Session]) -> None:
    store(sessions, [make_listing("1", age=timedelta(days=20))], MONDAY)
    store(sessions, [make_listing("1", age=timedelta(days=1))], MONDAY + timedelta(days=5))
    store(sessions, [make_listing("1")], MONDAY + timedelta(days=6))
    with sessions() as session:
        [row] = ListingRepository(session).active(MONDAY)
        assert row.posted_at is not None
        assert row.posted_at.date() == date(2026, 10, 13)


@pytest.mark.integration
def test_build_history(sessions: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in {"MIN_MODEL_ADS": 10, "MIN_GONE": 20, "MIN_MODEL_GONE": 20}.items():
        monkeypatch.setattr(market_history, name, value)
    ads = [
        make_listing(
            str(i), year=2010 + i % 10, price_usd=20_000 + i % 10 * 1_000, age=timedelta(0)
        )
        for i in range(100)
    ]
    for day in range(16):
        # Ten ads disappear every day.
        sweep(sessions, ads[min(day, 9) * 10 :], MONDAY + timedelta(days=day))
    olx = [make_listing("olx", source=Source.OLX, price_usd=None)]
    store(sessions, olx, MONDAY + timedelta(days=15))
    now = MONDAY + timedelta(days=16)
    with sessions() as session:
        rows = ListingRepository(session).active(MONDAY)
        result = build_history(rows, HistoryRepository(session), now)
    [model] = result["models"]
    assert (model["make"], model["ads"], len(model["years"])) == ("BMW", 100, 10)
    assert 0 < model["loss"] < 0.1
    [life] = result["lifetimes"]
    assert (life["source"], life["gone"]) == ("autoria", 90)
    assert life["on_sale"] == sorted(life["on_sale"], reverse=True)
    assert model["days"] == life["median_days"]
    assert [week["week"] for week in result["index"]] == ["2026-11-02", "2026-11-09"]
