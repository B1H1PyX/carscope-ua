"""Source-independent model of one car listing.

Only vehicle facts, price and a coarse location are kept. Seller names, phone
numbers, licence plates, VINs and exact coordinates are dropped on purpose: the
dashboard is market analytics, not a copy of anyone's personal data. Descriptions are kept only
as word codes (see ``description``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum


class Source(StrEnum):
    AUTORIA = "autoria"
    OLX = "olx"


class Fuel(StrEnum):
    PETROL = "petrol"
    DIESEL = "diesel"
    GAS_PETROL = "gas_petrol"
    HYBRID = "hybrid"
    ELECTRIC = "electric"
    OTHER = "other"


class Gearbox(StrEnum):
    MANUAL = "manual"
    AUTOMATIC = "automatic"


class Body(StrEnum):
    SEDAN = "sedan"
    HATCHBACK = "hatchback"
    WAGON = "wagon"
    SUV = "suv"
    MINIVAN = "minivan"
    COUPE = "coupe"
    CONVERTIBLE = "convertible"
    PICKUP = "pickup"
    VAN = "van"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class Listing:
    """One car offer as seen on a source at a point in time."""

    source: Source
    external_id: str
    url: str
    title: str
    make: str
    model: str
    make_slug: str
    model_slug: str
    year: int | None
    price_usd: int | None
    price_uah: int | None
    mileage_km: int | None = None
    fuel: Fuel | None = None
    engine_l: float | None = None
    gearbox: Gearbox | None = None
    body: Body | None = None
    city: str | None = None
    region: str | None = None
    accident: bool | None = None
    photo_url: str | None = None
    posted_at: datetime | None = None
    # For sites that show only a relative time ("5 days ago").
    age: timedelta | None = None
    generation: str | None = None
    power_hp: int | None = None
    trim: str | None = None
    drivable: bool | None = None
    words: tuple[int, ...] = ()
    tags: tuple[str, ...] = field(default_factory=tuple)

    @property
    def key(self) -> str:
        """Stable identity across scrapes: the same ad keeps its source id."""
        return f"{self.source.value}:{self.external_id}"
