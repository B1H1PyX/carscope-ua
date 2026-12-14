"""Source-independent model of one car listing.

Only vehicle facts, price and a coarse location are kept. Seller names, phone
numbers, licence plates, VINs and exact coordinates are dropped on purpose: the
dashboard is market analytics, not a copy of anyone's personal data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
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
    tags: tuple[str, ...] = field(default_factory=tuple)

    @property
    def key(self) -> str:
        """Stable identity across scrapes: the same ad keeps its source id."""
        return f"{self.source.value}:{self.external_id}"
