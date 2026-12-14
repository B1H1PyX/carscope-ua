"""Writes the static data files the dashboard reads (GitHub Pages has no backend).

``listings.json`` holds compact rows of every active listing; the browser filters
them. ``market.json`` holds aggregates and run history computed here once.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from carscope import __version__
from carscope.domain.analytics import cross_posted, group_prices, price_drop
from carscope.storage.models import ListingRow, ScrapeRunRow
from carscope.storage.repository import ListingRepository

# A listing not seen for this long is treated as sold or removed.
ACTIVE_WINDOW = timedelta(days=4)


def listing_row_to_compact(row: ListingRow, is_cross_posted: bool) -> dict[str, Any]:
    """Short keys keep the file small: thousands of rows are downloaded at once."""
    prices = [point.price_usd for point in row.prices]
    return {
        "id": row.key,
        "src": row.source,
        "url": row.url,
        "make": row.make,
        "model": row.model,
        "ms": row.model_slug,
        "y": row.year,
        "usd": row.price_usd,
        "km": row.mileage_km,
        "fuel": row.fuel,
        "eng": row.engine_l,
        "gb": row.gearbox,
        "body": row.body,
        "city": row.city,
        "reg": row.region,
        "dtp": row.accident,
        "img": row.photo_url,
        "seen": row.first_seen_at.date().isoformat(),
        "drop": price_drop(prices),
        "hist": prices if len(set(prices)) > 1 else None,
        "dup": is_cross_posted or None,
    }


def build_market(rows: Sequence[ListingRow], runs: Sequence[ScrapeRunRow]) -> dict[str, Any]:
    by_source: dict[str, int] = {}
    for row in rows:
        by_source[row.source] = by_source.get(row.source, 0) + 1
    new_per_day: dict[str, int] = {}
    for row in rows:
        day = row.first_seen_at.date().isoformat()
        new_per_day[day] = new_per_day.get(day, 0) + 1
    return {
        "total": len(rows),
        "by_source": by_source,
        "makes": [asdict(g) for g in group_prices(rows, lambda car: car.make, min_count=3)][:40],
        "regions": [asdict(g) for g in group_prices(rows, lambda car: car.region)],
        "years": sorted(
            (
                asdict(g)
                for g in group_prices(rows, lambda car: str(car.year) if car.year else None)
            ),
            key=lambda item: item["key"],
        ),
        "fuels": [asdict(g) for g in group_prices(rows, lambda car: car.fuel)],
        "new_per_day": [{"day": day, "count": n} for day, n in sorted(new_per_day.items())][-60:],
        "runs": [
            {
                "source": run.source,
                "started_at": run.started_at.isoformat(),
                "pages_ok": run.pages_ok,
                "pages_failed": run.pages_failed,
                "seen": run.seen,
                "created": run.created,
                "price_changes": run.price_changes,
            }
            for run in runs
        ],
    }


def export(repo: ListingRepository, out_dir: Path, now: datetime | None = None) -> dict[str, int]:
    now = now or datetime.now(UTC)
    rows = repo.active(now - ACTIVE_WINDOW)
    flagged = cross_posted(rows)
    compact = [listing_row_to_compact(row, index in flagged) for index, row in enumerate(rows)]
    market = build_market(rows, repo.recent_runs(30))
    market["generated_at"] = now.isoformat(timespec="seconds")
    market["version"] = __version__
    market["cross_posted"] = len(flagged)

    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "listings.json", compact)
    _write_json(out_dir / "market.json", market)
    return {"listings": len(compact), "cross_posted": len(flagged)}


def _write_json(path: Path, payload: object) -> None:
    # Write then rename, so the dashboard never reads a half-written file.
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), "utf-8")
    tmp.replace(path)
