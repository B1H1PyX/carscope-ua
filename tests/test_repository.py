from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session, sessionmaker

from carscope.domain.listing import Source
from carscope.storage.repository import ListingRepository
from tests.factories import make_listing

pytestmark = pytest.mark.integration

DAY1 = datetime(2026, 12, 1, 9, tzinfo=UTC)


def test_upsert_creates_then_tracks_daily_price(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        stats = ListingRepository(session).upsert([make_listing("1"), make_listing("2")], DAY1)
    assert (stats.seen, stats.created, stats.price_changes) == (2, 2, 0)

    # Same day, new price: today's point is overwritten, not duplicated.
    with sessions.begin() as session:
        ListingRepository(session).upsert(
            [make_listing("1", price_usd=29_500)], DAY1 + timedelta(hours=3)
        )
    # Next days: a price cut, then an unchanged price (no new point).
    with sessions.begin() as session:
        stats = ListingRepository(session).upsert(
            [make_listing("1", price_usd=28_000)], DAY1 + timedelta(days=1)
        )
    assert stats.price_changes == 1
    with sessions.begin() as session:
        ListingRepository(session).upsert(
            [make_listing("1", price_usd=28_000)], DAY1 + timedelta(days=2)
        )

    with sessions() as session:
        rows = {row.key: row for row in ListingRepository(session).active(DAY1)}
        prices = [(p.seen_on.day, p.price_usd) for p in rows["autoria:1"].prices]
        assert prices == [(1, 29_500), (2, 28_000)]
        assert rows["autoria:1"].first_seen_at.replace(tzinfo=UTC) == DAY1
        assert rows["autoria:1"].fuel == "diesel"


def test_active_window(sessions: sessionmaker[Session]) -> None:
    with sessions.begin() as session:
        repo = ListingRepository(session)
        repo.upsert([make_listing("old")], DAY1)
        repo.upsert([make_listing("new")], DAY1 + timedelta(days=10))
    with sessions() as session:
        keys = [row.key for row in ListingRepository(session).active(DAY1 + timedelta(days=5))]
    assert keys == ["autoria:new"]


def test_regions_are_learned_from_olx(sessions: sessionmaker[Session]) -> None:
    olx = make_listing("9", source=Source.OLX, city="Охтирка", region="Сумська")
    autoria = make_listing("10", city="Охтирка", region=None)
    with sessions.begin() as session:
        repo = ListingRepository(session)
        repo.upsert([olx, autoria], DAY1)
        assert repo.city_regions()["охтирка"] == "Сумська"
        assert repo.fill_missing_regions() == 1
    with sessions() as session:
        rows = {row.key: row.region for row in ListingRepository(session).active(DAY1)}
    assert rows["autoria:10"] == "Сумська"


def test_exchange_rate_moves_are_not_price_changes(sessions: sessionmaker[Session]) -> None:
    # 2902 -> 2900 is the same ad at another day's rate; 2900 -> 2850 is a real cut.
    for day, price in enumerate([2_902, 2_900, 2_850]):
        with sessions.begin() as session:
            stats = ListingRepository(session).upsert(
                [make_listing("1", price_usd=price)], DAY1 + timedelta(days=day)
            )
        assert stats.price_changes == (1 if day == 2 else 0)
    with sessions() as session:
        [row] = ListingRepository(session).active(DAY1)
        assert [point.price_usd for point in row.prices] == [2_902, 2_850]
