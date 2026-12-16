"""Relational schema. SQLite in CI and locally; any SQLAlchemy URL works (PostgreSQL)."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ListingRow(Base):
    __tablename__ = "listings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    source: Mapped[str] = mapped_column(String(16))
    external_id: Mapped[str] = mapped_column(String(32))
    url: Mapped[str] = mapped_column(String(512))
    title: Mapped[str] = mapped_column(String(256))
    make: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(96))
    make_slug: Mapped[str] = mapped_column(String(64))
    model_slug: Mapped[str] = mapped_column(String(96))
    year: Mapped[int | None] = mapped_column(Integer)
    price_usd: Mapped[int | None] = mapped_column(Integer)
    price_uah: Mapped[int | None] = mapped_column(Integer)
    mileage_km: Mapped[int | None] = mapped_column(Integer)
    fuel: Mapped[str | None] = mapped_column(String(16))
    engine_l: Mapped[float | None] = mapped_column(Float)
    gearbox: Mapped[str | None] = mapped_column(String(16))
    body: Mapped[str | None] = mapped_column(String(16))
    city: Mapped[str | None] = mapped_column(String(96))
    # Lower-cased in Python: SQLite's lower() only folds ASCII, not Cyrillic.
    city_key: Mapped[str | None] = mapped_column(String(96), index=True)
    region: Mapped[str | None] = mapped_column(String(48))
    accident: Mapped[bool | None] = mapped_column(Boolean)
    photo_url: Mapped[str | None] = mapped_column(String(512))
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    prices: Mapped[list[PricePointRow]] = relationship(
        back_populates="listing", cascade="all, delete-orphan", order_by="PricePointRow.seen_on"
    )

    details: Mapped[ListingDetailsRow | None] = relationship(cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_listings_make_model", "make_slug", "model_slug"),
        Index("ix_listings_region", "region"),
        Index("ix_listings_last_seen", "last_seen_at"),
    )


class ListingDetailsRow(Base):
    """What the ad says beyond the form fields. A separate table, so that databases created
    before it existed need no migration."""

    __tablename__ = "listing_details"

    listing_id: Mapped[int] = mapped_column(
        ForeignKey("listings.id", ondelete="CASCADE"), primary_key=True
    )
    generation: Mapped[str | None] = mapped_column(String(48))
    power_hp: Mapped[int | None] = mapped_column(Integer)
    trim: Mapped[str | None] = mapped_column(String(48))
    drivable: Mapped[bool | None] = mapped_column(Boolean)
    # Little-endian uint16 word codes, see ``carscope.domain.description``.
    words: Mapped[bytes] = mapped_column(LargeBinary, default=b"")


class PricePointRow(Base):
    """One price per listing per day: enough for trends, small enough for SQLite."""

    __tablename__ = "price_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    seen_on: Mapped[date] = mapped_column(Date)
    price_usd: Mapped[int | None] = mapped_column(Integer)

    listing: Mapped[ListingRow] = relationship(back_populates="prices")

    __table_args__ = (UniqueConstraint("listing_id", "seen_on"),)


class ScrapeRunRow(Base):
    __tablename__ = "scrape_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(16))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pages_ok: Mapped[int] = mapped_column(Integer, default=0)
    pages_failed: Mapped[int] = mapped_column(Integer, default=0)
    seen: Mapped[int] = mapped_column(Integer, default=0)
    created: Mapped[int] = mapped_column(Integer, default=0)
    price_changes: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(String(512))


class CrawlCursorRow(Base):
    """Where the next run of a source resumes when a full crawl takes more than one run."""

    __tablename__ = "crawl_cursors"

    source: Mapped[str] = mapped_column(String(16), primary_key=True)
    next_page: Mapped[int] = mapped_column(Integer, default=0)


class SweepRow(Base):
    """One full pass over a source, possibly spread over several runs.

    Only complete passes can tell that an ad has disappeared.
    """

    __tablename__ = "sweeps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(16), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
