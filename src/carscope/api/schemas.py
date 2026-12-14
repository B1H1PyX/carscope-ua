from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class ListingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    source: str
    url: str
    title: str
    make: str
    model: str
    year: int | None
    price_usd: int | None
    price_uah: int | None
    mileage_km: int | None
    fuel: str | None
    engine_l: float | None
    gearbox: str | None
    body: str | None
    city: str | None
    region: str | None
    accident: bool | None
    photo_url: str | None
    first_seen_at: datetime
    last_seen_at: datetime


class ListingPage(BaseModel):
    total: int
    items: list[ListingOut]


class PricePointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seen_on: date
    price_usd: int | None


class GroupOut(BaseModel):
    key: str
    count: int
    median_usd: float | None
    p25_usd: float | None
    p75_usd: float | None


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: str
    started_at: datetime
    finished_at: datetime | None
    pages_ok: int
    pages_failed: int
    seen: int
    created: int
    price_changes: int
