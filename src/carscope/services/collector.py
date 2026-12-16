"""One scrape run: follow a source's crawl plan, parse and store each page, log the run."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy.orm import Session, sessionmaker

from carscope.sources.base import MarketplaceSource, Page, ParseError
from carscope.sources.http import FetchError
from carscope.storage.models import ScrapeRunRow
from carscope.storage.repository import ListingRepository

logger = logging.getLogger(__name__)


class PageFetcher(Protocol):
    async def get_text(self, url: str) -> str: ...


@dataclass(frozen=True, slots=True)
class RunReport:
    source: str
    pages_ok: int
    pages_failed: int
    seen: int
    created: int
    price_changes: int
    error: str | None


class Collector:
    # Stop a run after this many failed pages in a row: the site is blocking or changed.
    MAX_CONSECUTIVE_FAILURES = 3

    def __init__(
        self,
        fetcher: PageFetcher,
        sessions: sessionmaker[Session],
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._fetcher = fetcher
        self._sessions = sessions
        self._clock = clock

    async def run(
        self,
        source: MarketplaceSource,
        rates: Mapping[str, float],
        *,
        max_pages: int | None = None,
        deadline: datetime | None = None,
    ) -> RunReport:
        """Fetch pages until the plan ends, ``max_pages`` is reached or time runs out.

        ``deadline`` lets a scheduled job stop in time to save and publish what it has.
        """
        started = self._clock()
        pages_ok = pages_failed = seen = created = price_changes = 0
        requested = consecutive_failures = 0
        error: str | None = None
        with self._sessions.begin() as session:
            repo = ListingRepository(session)
            resume = repo.cursor(source.source.value)
            if not resume:
                repo.drop_sweep(source.source.value)
                repo.open_sweep(source.source.value, started)
        if resume:
            logger.info("%s: resuming the full crawl at page %d", source.source, resume)
        plan = source.walk(resume)
        url = next(plan, None)
        while url is not None:
            if max_pages is not None and requested >= max_pages:
                break
            if deadline is not None and self._clock() >= deadline:
                logger.info("%s: time budget used up", source.source)
                break
            requested += 1
            result: Page | None
            try:
                html = await self._fetcher.get_text(url)
                result = source.parse_page(html, rates)
            except (FetchError, ParseError, ValueError) as exc:
                result = None
                pages_failed += 1
                consecutive_failures += 1
                error = f"{url}: {exc}"[:500]
                logger.warning("%s %s", source.source, error)
                if consecutive_failures >= self.MAX_CONSECUTIVE_FAILURES:
                    break
            else:
                consecutive_failures = 0
                if result.listings:
                    with self._sessions.begin() as session:
                        stats = ListingRepository(session).upsert(result.listings, self._clock())
                    pages_ok += 1
                    seen += stats.seen
                    created += stats.created
                    price_changes += stats.price_changes
                    if pages_ok % 50 == 1:
                        logger.info(
                            "%s: %d pages, %d listings so far", source.source, pages_ok, seen
                        )
            try:
                url = plan.send(result)
            except StopIteration:
                url = None

        report = RunReport(
            source=source.source.value,
            pages_ok=pages_ok,
            pages_failed=pages_failed,
            seen=seen,
            created=created,
            price_changes=price_changes,
            error=error if pages_failed else None,
        )
        with self._sessions.begin() as session:
            repo = ListingRepository(session)
            repo.add_run(
                ScrapeRunRow(
                    source=report.source,
                    started_at=started,
                    finished_at=self._clock(),
                    pages_ok=pages_ok,
                    pages_failed=pages_failed,
                    seen=seen,
                    created=created,
                    price_changes=price_changes,
                    error=report.error,
                )
            )
            repo.save_cursor(report.source, source.position)
            if url is None:  # the plan ran to its end: every page was visited
                repo.close_sweep(report.source, self._clock())
            repo.fill_missing_regions()
        return report
