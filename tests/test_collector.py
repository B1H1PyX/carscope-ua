from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from carscope.services.collector import Collector
from carscope.sources.autoria import AutoRiaSource
from carscope.sources.http import FetchError
from carscope.storage.models import SweepRow
from carscope.storage.repository import ListingRepository
from tests.conftest import RATES
from tests.pages import autoria_card, autoria_page

pytestmark = pytest.mark.integration


class FakeFetcher:
    def __init__(self, pages: dict[int, str | Exception]) -> None:
        self.pages = pages
        self.requested: list[str] = []

    async def get_text(self, url: str) -> str:
        self.requested.append(url)
        page = int(url.split("page=")[1].split("&")[0])
        result = self.pages.get(page, autoria_page([]))
        if isinstance(result, Exception):
            raise result
        return result


def clock() -> datetime:
    return datetime(2026, 12, 1, tzinfo=UTC)


async def test_run_stores_pages_until_empty(sessions: sessionmaker[Session]) -> None:
    fetcher = FakeFetcher(
        {0: autoria_page([autoria_card(1), autoria_card(2)]), 1: autoria_page([autoria_card(3)])}
    )
    report = await Collector(fetcher, sessions, clock).run(AutoRiaSource(), RATES, max_pages=5)
    assert (report.pages_ok, report.seen, report.created, report.error) == (2, 3, 3, None)
    assert len(fetcher.requested) == 3  # stopped at the first empty page
    with sessions() as session:
        repo = ListingRepository(session)
        assert len(repo.active(clock())) == 3
        [run] = repo.recent_runs()
        assert (run.source, run.pages_ok, run.created) == ("autoria", 2, 3)


async def test_run_skips_bad_page_and_stops_after_repeated_failures(
    sessions: sessionmaker[Session],
) -> None:
    pages: dict[int, str | Exception] = {
        0: "<html>captcha</html>",
        1: autoria_page([autoria_card(1)]),
        2: FetchError("HTTP 403"),
        3: FetchError("HTTP 403"),
        4: FetchError("HTTP 403"),
        5: autoria_page([autoria_card(2)]),
    }
    fetcher = FakeFetcher(pages)
    report = await Collector(fetcher, sessions, clock).run(AutoRiaSource(), RATES, max_pages=10)
    assert (report.pages_ok, report.pages_failed, report.seen) == (1, 4, 1)
    assert report.error is not None and "HTTP 403" in report.error
    assert len(fetcher.requested) == 5


async def test_run_respects_page_limit_and_deadline(sessions: sessionmaker[Session]) -> None:
    pages: dict[int, str | Exception] = {n: autoria_page([autoria_card(n + 1)]) for n in range(10)}
    fetcher = FakeFetcher(pages)
    report = await Collector(fetcher, sessions, clock).run(AutoRiaSource(), RATES, max_pages=4)
    assert (report.pages_ok, len(fetcher.requested)) == (4, 4)

    late = FakeFetcher(pages)
    report = await Collector(late, sessions, clock).run(AutoRiaSource(), RATES, deadline=clock())
    assert (report.pages_ok, late.requested) == (0, [])


async def test_run_saves_and_resumes_the_crawl_position(sessions: sessionmaker[Session]) -> None:
    pages: dict[int, str | Exception] = {n: autoria_page([autoria_card(n + 1)]) for n in range(200)}
    collector = Collector(FakeFetcher(pages), sessions, clock)
    await collector.run(AutoRiaSource(), RATES, max_pages=60)
    with sessions() as session:
        assert ListingRepository(session).cursor("autoria") == 60

    resumed = FakeFetcher(pages)
    await Collector(resumed, sessions, clock).run(AutoRiaSource(), RATES, max_pages=45)
    requested = [int(url.split("page=")[1].split("&")[0]) for url in resumed.requested]
    assert requested[0] == 0 and requested[-5:] == [60, 61, 62, 63, 64]
    with sessions() as session:
        assert ListingRepository(session).cursor("autoria") == 65


async def test_sweep_closes_only_when_every_page_was_visited(
    sessions: sessionmaker[Session],
) -> None:
    pages: dict[int, str | Exception] = {
        page: autoria_page([autoria_card(page + 1)]) for page in range(50)
    }

    def finished() -> list[bool]:
        with sessions() as session:
            return [row.finished_at is not None for row in session.scalars(select(SweepRow))]

    collector = Collector(FakeFetcher(pages), sessions, clock)
    await collector.run(AutoRiaSource(), RATES, max_pages=45)
    assert finished() == [False]
    await collector.run(AutoRiaSource(), RATES)  # resumes and reaches the empty page
    assert finished() == [True]
    await collector.run(AutoRiaSource(), RATES, max_pages=3)  # the next sweep begins
    assert finished() == [True, False]


async def test_details_reach_the_database(sessions: sessionmaker[Session]) -> None:
    card = autoria_card(
        1,
        subtitle="F10  •  530d AT (258 к.с.)  •  M-Sport",
        description="Не битий, тел. 067 000 00 00",
        published="2 дні тому",
        labels=["Не на ходу"],
    )
    await Collector(FakeFetcher({0: autoria_page([card])}), sessions, clock).run(
        AutoRiaSource(), RATES
    )
    with sessions() as session:
        [row] = ListingRepository(session).active(clock())
        assert row.details is not None
        assert (row.details.generation, row.details.power_hp) == ("F10", 258)
        assert (row.details.trim, row.details.drivable) == ("M-Sport", False)
        assert len(row.details.words) == 4  # two words, two bytes each, no phone number
        assert row.posted_at is not None
        assert row.posted_at.day == 29
