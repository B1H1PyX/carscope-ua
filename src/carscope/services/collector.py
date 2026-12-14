"""One scrape run: fetch N search pages of a source, parse, store, log the run."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy.orm import Session, sessionmaker

from carscope.sources.base import MarketplaceSource, ParseError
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
        self, source: MarketplaceSource, pages: int, rates: Mapping[str, float]
    ) -> RunReport:
        started = self._clock()
        pages_ok = pages_failed = seen = created = price_changes = 0
        consecutive_failures = 0
        error: str | None = None
        for page in range(pages):
            try:
                html = await self._fetcher.get_text(source.page_url(page))
                listings = source.parse(html, rates)
            except (FetchError, ParseError, ValueError) as exc:
                pages_failed += 1
                consecutive_failures += 1
                error = f"page {page}: {exc}"[:500]
                logger.warning("%s %s", source.source, error)
                if consecutive_failures >= self.MAX_CONSECUTIVE_FAILURES:
                    break
                continue
            consecutive_failures = 0
            if not listings:
                # An empty page means we ran past the last page of results.
                break
            with self._sessions.begin() as session:
                stats = ListingRepository(session).upsert(listings, self._clock())
            pages_ok += 1
            seen += stats.seen
            created += stats.created
            price_changes += stats.price_changes
            logger.info("%s page %d: %d listings", source.source, page, stats.seen)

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
            repo.fill_missing_regions()
        return report
