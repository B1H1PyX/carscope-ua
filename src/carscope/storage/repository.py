"""Persistence of listings, daily prices and scrape runs."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from carscope.domain.analytics import is_price_change
from carscope.domain.listing import Listing
from carscope.storage.models import CrawlCursorRow, ListingRow, PricePointRow, ScrapeRunRow

_COPIED_FIELDS = (
    "url", "title", "make", "model", "make_slug", "model_slug", "year", "price_usd",
    "price_uah", "mileage_km", "engine_l", "city", "region", "accident", "photo_url",
    "posted_at",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class UpsertStats:
    seen: int
    created: int
    price_changes: int


class ListingRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def upsert(self, listings: Sequence[Listing], seen_at: datetime) -> UpsertStats:
        """Insert new listings, refresh known ones and record today's price.

        A listing that comes back with another price gets a new price point, so the
        dashboard can show price drops without keeping a row per scrape.
        """
        keys = [listing.key for listing in listings]
        existing = {
            row.key: row
            for row in self._session.scalars(
                select(ListingRow)
                .where(ListingRow.key.in_(keys))
                .options(selectinload(ListingRow.prices))
            )
        }
        created = price_changes = 0
        today = seen_at.date()
        for listing in listings:
            row = existing.get(listing.key)
            if row is None:
                row = ListingRow(
                    key=listing.key,
                    source=listing.source.value,
                    external_id=listing.external_id,
                    first_seen_at=seen_at,
                    last_seen_at=seen_at,
                )
                self._session.add(row)
                existing[listing.key] = row
                created += 1
            changed = is_price_change(row.price_usd, listing.price_usd)
            if row.prices and changed and listing.price_usd is not None:
                price_changes += 1
            for field in _COPIED_FIELDS:
                setattr(row, field, getattr(listing, field))
            row.fuel = listing.fuel.value if listing.fuel else None
            row.gearbox = listing.gearbox.value if listing.gearbox else None
            row.body = listing.body.value if listing.body else None
            row.city_key = listing.city.lower() if listing.city else None
            row.last_seen_at = seen_at
            last = row.prices[-1] if row.prices else None
            if last is not None and last.seen_on == today:
                if changed:
                    last.price_usd = listing.price_usd
            elif last is None or changed:
                row.prices.append(PricePointRow(seen_on=today, price_usd=listing.price_usd))
        self._session.flush()
        return UpsertStats(seen=len(listings), created=created, price_changes=price_changes)

    def active(self, seen_since: datetime) -> list[ListingRow]:
        return list(
            self._session.scalars(
                select(ListingRow)
                .where(ListingRow.last_seen_at >= seen_since)
                .options(selectinload(ListingRow.prices))
                .order_by(ListingRow.id)
            )
        )

    def all_with_regions(self) -> Iterable[tuple[str, str]]:
        rows = self._session.execute(
            select(ListingRow.city, ListingRow.region).where(
                ListingRow.city.is_not(None), ListingRow.region.is_not(None)
            )
        )
        return [(str(city), str(region)) for city, region in rows]

    def city_regions(self) -> dict[str, str]:
        """City -> most common oblast, learned from listings that carry both (OLX)."""
        votes: dict[str, Counter[str]] = {}
        for city, region in self.all_with_regions():
            votes.setdefault(city.lower(), Counter())[region] += 1
        return {city: counter.most_common(1)[0][0] for city, counter in votes.items()}

    def fill_missing_regions(self) -> int:
        lookup = self.city_regions()
        updated = 0
        for row in self._session.scalars(
            select(ListingRow).where(ListingRow.region.is_(None), ListingRow.city.is_not(None))
        ):
            region = lookup.get((row.city or "").lower())
            if region:
                row.region = region
                updated += 1
        self._session.flush()
        return updated

    def add_run(self, run: ScrapeRunRow) -> ScrapeRunRow:
        self._session.add(run)
        self._session.flush()
        return run

    def cursor(self, source: str) -> int:
        row = self._session.get(CrawlCursorRow, source)
        return row.next_page if row else 0

    def save_cursor(self, source: str, next_page: int) -> None:
        row = self._session.get(CrawlCursorRow, source)
        if row is None:
            self._session.add(CrawlCursorRow(source=source, next_page=next_page))
        else:
            row.next_page = next_page
        self._session.flush()

    def recent_runs(self, limit: int = 20) -> list[ScrapeRunRow]:
        return list(
            self._session.scalars(
                select(ScrapeRunRow).order_by(ScrapeRunRow.started_at.desc()).limit(limit)
            )
        )
