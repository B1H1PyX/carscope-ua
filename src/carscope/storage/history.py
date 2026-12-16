"""SQL behind the market history: weekly price cells and the life of every ad."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import NamedTuple

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from carscope.domain.history import AdSpan, Cell
from carscope.storage.models import ListingRow, SweepRow

# Median price of every model and year during one week. An ad counts in a week when it was
# on sale in it, with the last price known by the end of that week. AUTO.RIA only: it shows
# dollar prices, while OLX prices carry its daily exchange rate.
_WEEK_CELLS = text("""
WITH on_sale AS (
    SELECT l.make_slug, l.model_slug, l.year,
           (SELECT p.price_usd FROM price_points p
             WHERE p.listing_id = l.id AND p.seen_on <= :last_day
             ORDER BY p.seen_on DESC LIMIT 1) AS price
      FROM listings l
     WHERE l.source = 'autoria' AND l.year IS NOT NULL
       AND l.first_seen_at < :week_end AND l.last_seen_at >= :week_start
),
ranked AS (
    SELECT make_slug, model_slug, year, price,
           ROW_NUMBER() OVER (PARTITION BY make_slug, model_slug, year ORDER BY price) AS place,
           COUNT(*) OVER (PARTITION BY make_slug, model_slug, year) AS ads
      FROM on_sale
     WHERE price > 0
)
SELECT make_slug, model_slug, year, AVG(price) AS median, MAX(ads) AS ads
  FROM ranked
 WHERE ads >= :min_ads AND place IN ((ads + 1) / 2, (ads + 2) / 2)
 GROUP BY make_slug, model_slug, year
""")


class LivedAd(NamedTuple):
    source: str
    model: tuple[str, str]
    span: AdSpan


class HistoryRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def first_day(self) -> date | None:
        first = self._session.scalar(
            select(ListingRow.first_seen_at).order_by(ListingRow.first_seen_at).limit(1)
        )
        return first.date() if first else None

    def week_cells(self, monday: date, min_ads: int = 5) -> dict[Cell, tuple[float, int]]:
        end = monday + timedelta(days=7)
        rows = self._session.execute(
            _WEEK_CELLS,
            {
                "last_day": (end - timedelta(days=1)).isoformat(),
                "week_start": monday.isoformat(),
                "week_end": end.isoformat(),
                "min_ads": min_ads,
            },
        )
        return {
            (make, model, year): (float(median), ads) for make, model, year, median, ads in rows
        }

    def gone_before(self) -> dict[str, datetime]:
        """Per source, the time since when an unseen ad counts as gone.

        One sweep can miss an ad: while it runs, removed ads shift the rest between pages.
        So an ad has to be missing from two complete sweeps in a row.
        """
        cutoffs: dict[str, datetime] = {}
        finished = (
            select(SweepRow)
            .where(SweepRow.finished_at.is_not(None))
            .order_by(SweepRow.started_at.desc())
        )
        seen: dict[str, int] = {}
        for sweep in self._session.scalars(finished):
            seen[sweep.source] = seen.get(sweep.source, 0) + 1
            if seen[sweep.source] == 2:
                cutoffs[sweep.source] = as_utc(sweep.started_at)
        return cutoffs

    def lived_ads(self) -> Iterator[LivedAd]:
        cutoffs = self.gone_before()
        rows = self._session.execute(
            select(
                ListingRow.source,
                ListingRow.make_slug,
                ListingRow.model_slug,
                ListingRow.posted_at,
                ListingRow.first_seen_at,
                ListingRow.last_seen_at,
            ).where(ListingRow.posted_at.is_not(None), ListingRow.source.in_(cutoffs))
        )
        day = timedelta(days=1)
        for source, make, model, posted_at, first_seen, last_seen in rows:
            if posted_at is None:  # excluded by the query, checked for the type
                continue
            posted = as_utc(posted_at)
            entered = max(0.0, (as_utc(first_seen) - posted) / day)
            left = max(entered, (as_utc(last_seen) - posted) / day)
            gone = as_utc(last_seen) < cutoffs[source]
            yield LivedAd(source, (make, model), AdSpan(entered, left, gone))


def as_utc(moment: datetime) -> datetime:
    """SQLite returns stored times without a zone; they are all UTC."""
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)
