"""Builds ``history.json``: how models lose value, how long ads live, where prices go."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

from carscope.domain.analytics import price_drop, seller_prices
from carscope.domain.history import (
    AdSpan,
    median_days,
    price_by_year,
    price_index,
    survival_curve,
    yearly_loss,
)
from carscope.domain.stats import percentile
from carscope.storage.history import HistoryRepository
from carscope.storage.models import ListingRow

MIN_MODEL_ADS = 150
# The index and the ad lifetimes mean little until the market has been watched for a while.
MIN_WATCHED_DAYS = 7
MIN_GONE = 200
MIN_MODEL_GONE = 60
MAX_WEEKS = 52


def build_history(
    rows: Sequence[ListingRow], history: HistoryRepository, now: datetime
) -> dict[str, Any]:
    start = history.first_day() or now.date()
    watched_days = (now.date() - start).days
    lifetimes, lifetime_by_model = _lifetimes(history, watched_days)
    return {
        "since": start.isoformat(),
        "watched_days": watched_days,
        "models": _models(rows, lifetime_by_model, now.year),
        "cuts": _cuts(rows),
        "lifetimes": lifetimes,
        "index": _index(history, start, now),
    }


def _models(
    rows: Sequence[ListingRow], days: dict[tuple[str, str], int], this_year: int
) -> list[dict[str, Any]]:
    """Depreciation of every common model, most advertised first."""
    groups: dict[tuple[str, str], list[ListingRow]] = defaultdict(list)
    for row in rows:
        if row.price_usd and row.year and this_year - 25 <= row.year <= this_year:
            groups[row.make_slug, row.model_slug].append(row)
    models = []
    for key, cars in groups.items():
        if len(cars) < MIN_MODEL_ADS:
            continue
        curve = price_by_year((car.year or 0, car.price_usd or 0) for car in cars)
        loss = yearly_loss(curve)
        if loss is None:
            continue
        models.append(
            {
                "make": cars[0].make,
                "model": cars[0].model,
                "slug": key[1],
                "ads": len(cars),
                "loss": round(loss, 4),
                "years": [list(point) for point in curve],
                "days": days.get(key),
            }
        )
    return sorted(models, key=lambda item: -int(item["ads"]))


def _cuts(rows: Sequence[ListingRow]) -> dict[str, Any]:
    shares = []
    for row in rows:
        prices = seller_prices([point.price_usd for point in row.prices])
        drop = price_drop(prices)
        if drop:
            shares.append(drop / max(price for price in prices if price))
    shares.sort()
    return {
        "share": round(len(shares) / len(rows), 4) if rows else 0,
        "median": round(percentile(shares, 0.5) or 0, 4),
    }


def _lifetimes(
    history: HistoryRepository, watched_days: int
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], int]]:
    """Survival curves per site and median days per model.

    Sites are kept apart: they remove old ads by different rules.
    """
    if watched_days < MIN_WATCHED_DAYS:
        return [], {}
    by_source: dict[str, list[AdSpan]] = defaultdict(list)
    by_model: dict[tuple[str, str], list[AdSpan]] = defaultdict(list)
    for ad in history.lived_ads():
        by_source[ad.source].append(ad.span)
        if ad.source == "autoria":
            by_model[ad.model].append(ad.span)
    curves = []
    for source, spans in sorted(by_source.items()):
        gone = sum(span.gone for span in spans)
        if gone < MIN_GONE:
            continue
        curve = survival_curve(spans)
        curves.append(
            {
                "source": source,
                "gone": gone,
                "median_days": median_days(curve),
                "on_sale": [round(share, 4) for share in curve],
            }
        )
    models = {}
    for model, spans in by_model.items():
        if sum(span.gone for span in spans) >= MIN_MODEL_GONE:
            days = median_days(survival_curve(spans))
            if days is not None:
                models[model] = days
    return curves, models


def _index(history: HistoryRepository, start: date, now: datetime) -> list[dict[str, Any]]:
    """Weekly price index over finished weeks."""
    monday = start - timedelta(days=start.weekday())
    this_monday = now.astimezone(UTC).date() - timedelta(days=now.astimezone(UTC).weekday())
    weeks = []
    while monday < this_monday:
        weeks.append(monday)
        monday += timedelta(days=7)
    weeks = weeks[-MAX_WEEKS:]
    levels = price_index([history.week_cells(week) for week in weeks])
    return [
        {"week": week.isoformat(), "level": round(level, 2)}
        for week, level in zip(weeks, levels, strict=True)
    ]
