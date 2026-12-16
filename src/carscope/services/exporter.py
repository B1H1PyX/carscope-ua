"""Writes the static data files the dashboard reads (GitHub Pages has no backend).

The full market is a few hundred thousand cars, so the files are laid out for size:

* ``cars.json`` - every active car as parallel columns of small integers, with each
  repeated string (make, model, city, oblast) stored once in a lookup list. The browser
  filters and aggregates these columns.
* ``details/<n>.json`` - link, photo and price history, ``DETAIL_CHUNK`` cars per file in
  the same order, fetched only for the cards on screen.
* ``market.json`` - run history and totals computed here once.
* ``history.json`` - depreciation, ad lifetimes and the price index.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from carscope import __version__
from carscope.domain.analytics import cross_posted, group_prices, price_drop, seller_prices
from carscope.services.market_history import build_history
from carscope.storage.history import HistoryRepository
from carscope.storage.models import ListingRow, ScrapeRunRow
from carscope.storage.repository import ListingRepository

# A listing not seen for this long is treated as sold or removed.
ACTIVE_WINDOW = timedelta(days=4)
DETAIL_CHUNK = 1000
SOURCES = ("autoria", "olx")
FUELS = ("petrol", "diesel", "gas_petrol", "hybrid", "electric", "other")
GEARBOXES = ("manual", "automatic")
BODIES = (
    "sedan", "hatchback", "wagon", "suv", "minivan", "coupe", "convertible", "pickup", "van",
    "other",
)  # fmt: skip
# Short URL prefixes keep the detail files small; the dashboard adds them back.
URL_PREFIXES = {
    "autoria": "https://auto.ria.com/uk/auto_",
    "olx": "https://www.olx.ua/d/uk/obyavlenie/",
}


class _Lookup:
    """Interns strings: each distinct value is written once, rows store its index."""

    def __init__(self, fixed: Sequence[str] = ()) -> None:
        self.values: list[str] = list(fixed)
        self._index = {value: i for i, value in enumerate(self.values)}

    def __call__(self, value: str | None) -> int:
        if value is None:
            return -1
        index = self._index.get(value)
        if index is None:
            index = self._index[value] = len(self.values)
            self.values.append(value)
        return index


def build_cars(
    rows: Sequence[ListingRow], flagged: set[int], epoch: date
) -> tuple[dict[str, Any], list[list[Any]]]:
    """Column-oriented rows plus the per-car details, both in the order of ``rows``.

    ``-1`` marks a missing value in every integer column.
    """
    makes, models, cities, regions = _Lookup(), _Lookup(), _Lookup(), _Lookup()
    fuels, gearboxes, bodies = _Lookup(FUELS), _Lookup(GEARBOXES), _Lookup(BODIES)
    model_slugs: list[str] = []
    columns: dict[str, list[int]] = {
        name: []
        for name in (
            "src", "make", "model", "y", "usd", "km", "fuel", "eng", "gb", "body", "city",
            "reg", "flags", "seen", "drop",
        )
    }  # fmt: skip
    details: list[list[Any]] = []
    for index, row in enumerate(rows):
        prices = seller_prices([point.price_usd for point in row.prices])
        model = models(f"{row.make}\x1f{row.model}")
        if model == len(model_slugs):
            model_slugs.append(row.model_slug)
        flags = (1 if row.accident else 0) | (2 if index in flagged else 0)
        values = {
            "src": SOURCES.index(row.source),
            "make": makes(row.make),
            "model": model,
            "y": row.year,
            "usd": row.price_usd,
            "km": row.mileage_km,
            "fuel": fuels(row.fuel),
            "eng": round(row.engine_l * 10) if row.engine_l else None,
            "gb": gearboxes(row.gearbox),
            "body": bodies(row.body),
            "city": cities(row.city),
            "reg": regions(row.region),
            "flags": flags,
            "seen": (row.first_seen_at.date() - epoch).days,
            "drop": price_drop(prices),
        }
        for name, value in values.items():
            columns[name].append(-1 if value is None else value)
        prefix = URL_PREFIXES.get(row.source, "")
        url = row.url[len(prefix) :] if prefix and row.url.startswith(prefix) else row.url
        details.append([url, row.photo_url, prices if len(set(prices)) > 1 else None])
    lookups = {
        "sources": list(SOURCES),
        "makes": makes.values,
        "models": [value.split("\x1f", 1)[1] for value in models.values],
        "model_makes": [makes(value.split("\x1f", 1)[0]) for value in models.values],
        "model_slugs": model_slugs,
        "cities": cities.values,
        "regions": regions.values,
        "fuels": fuels.values,
        "gearboxes": gearboxes.values,
        "bodies": bodies.values,
        "url_prefixes": URL_PREFIXES,
    }
    payload = {
        "count": len(rows),
        "epoch": epoch.isoformat(),
        "detail_chunk": DETAIL_CHUNK,
        **lookups,
        "columns": columns,
    }
    return payload, details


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


def export(
    repo: ListingRepository,
    history: HistoryRepository,
    out_dir: Path,
    now: datetime | None = None,
) -> dict[str, int]:
    now = now or datetime.now(UTC)
    # Newest first, so the default "newest" view needs only the first detail files.
    rows = sorted(
        repo.active(now - ACTIVE_WINDOW), key=lambda row: (row.first_seen_at, row.id), reverse=True
    )
    flagged = cross_posted(rows)
    epoch = min((row.first_seen_at.date() for row in rows), default=now.date())
    cars, details = build_cars(rows, flagged, epoch)
    market = build_market(rows, repo.recent_runs(30))
    market["generated_at"] = now.isoformat(timespec="seconds")
    market["version"] = __version__
    market["cross_posted"] = len(flagged)

    out_dir.mkdir(parents=True, exist_ok=True)
    detail_dir = out_dir / "details"
    staging = out_dir / "details.tmp"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir()
    for start in range(0, len(details), DETAIL_CHUNK):
        _write_json(
            staging / f"{start // DETAIL_CHUNK}.json", details[start : start + DETAIL_CHUNK]
        )
    shutil.rmtree(detail_dir, ignore_errors=True)
    staging.replace(detail_dir)
    _write_json(out_dir / "cars.json", cars)
    _write_json(out_dir / "market.json", market)
    _write_json(out_dir / "history.json", build_history(rows, history, now))
    (out_dir / "listings.json").unlink(missing_ok=True)  # the pre-0.2 single-file format
    return {"listings": len(rows), "cross_posted": len(flagged)}


def _write_json(path: Path, payload: object) -> None:
    # Write then rename, so the dashboard never reads a half-written file.
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), "utf-8")
    tmp.replace(path)
