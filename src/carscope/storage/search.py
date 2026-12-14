"""Filtered listing search for the API (the static dashboard filters in the browser)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from carscope.storage.models import ListingRow

SortKey = Literal["new", "price", "-price", "year", "-year", "km"]

_ORDER: dict[str, ColumnElement[Any]] = {
    "new": ListingRow.first_seen_at.desc(),
    "price": ListingRow.price_usd.asc(),
    "-price": ListingRow.price_usd.desc(),
    "year": ListingRow.year.asc(),
    "-year": ListingRow.year.desc(),
    "km": ListingRow.mileage_km.asc(),
}


@dataclass(frozen=True, slots=True)
class ListingFilter:
    seen_since: datetime
    make: str | None = None
    model: str | None = None
    region: str | None = None
    city: str | None = None
    source: str | None = None
    fuel: str | None = None
    gearbox: str | None = None
    body: str | None = None
    year_min: int | None = None
    year_max: int | None = None
    price_min: int | None = None
    price_max: int | None = None
    km_max: int | None = None
    no_accident: bool = False

    def apply(self, query: Select[Any]) -> Select[Any]:
        query = query.where(ListingRow.last_seen_at >= self.seen_since)
        equal = {
            ListingRow.make_slug: self.make,
            ListingRow.model_slug: self.model,
            ListingRow.region: self.region,
            ListingRow.source: self.source,
            ListingRow.fuel: self.fuel,
            ListingRow.gearbox: self.gearbox,
            ListingRow.body: self.body,
        }
        for column, value in equal.items():
            if value:
                query = query.where(column == value)
        if self.city:
            query = query.where(ListingRow.city_key == self.city.lower())
        ranges: tuple[tuple[InstrumentedAttribute[Any], int | None, int | None], ...] = (
            (ListingRow.year, self.year_min, self.year_max),
            (ListingRow.price_usd, self.price_min, self.price_max),
            (ListingRow.mileage_km, None, self.km_max),
        )
        for column, low, high in ranges:
            if low is not None:
                query = query.where(column >= low)
            if high is not None:
                query = query.where(column <= high)
        if self.no_accident:
            query = query.where(ListingRow.accident.is_not(True))
        return query


def search(
    session: Session, flt: ListingFilter, sort: SortKey, limit: int, offset: int
) -> tuple[int, list[ListingRow]]:
    base = flt.apply(select(ListingRow))
    total = session.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows: list[ListingRow] = list(
        session.scalars(base.order_by(_ORDER[sort], ListingRow.id).limit(limit).offset(offset))
    )
    return total, rows
