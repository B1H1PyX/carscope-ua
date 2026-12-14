"""Read-only JSON API over the collected data (``carscope serve``)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from carscope import __version__
from carscope.api.schemas import GroupOut, ListingOut, ListingPage, PricePointOut, RunOut
from carscope.domain.analytics import group_prices
from carscope.services.exporter import ACTIVE_WINDOW
from carscope.storage.models import ListingRow
from carscope.storage.repository import ListingRepository
from carscope.storage.search import ListingFilter, SortKey, search


def get_session(request: Request) -> Iterator[Session]:
    sessions: sessionmaker[Session] = request.app.state.sessions
    with sessions() as session:
        yield session


# Module level on purpose: with postponed annotations FastAPI resolves this name from
# the module globals, so a local alias inside create_app() would not be found.
DbSession = Annotated[Session, Depends(get_session)]

GroupBy = Literal["make", "model", "region", "city", "year", "fuel", "body", "gearbox", "source"]


def create_app(sessions: sessionmaker[Session], cors_origins: list[str] | None = None) -> FastAPI:
    app = FastAPI(title="CarScope UA API", version=__version__)
    app.state.sessions = sessions
    if cors_origins:
        app.add_middleware(
            CORSMiddleware, allow_origins=cors_origins, allow_methods=["GET"], allow_headers=[]
        )

    def active_since() -> datetime:
        return datetime.now(UTC) - ACTIVE_WINDOW

    # Sync handlers: FastAPI runs them in a worker thread, so SQLite I/O does not
    # block the event loop.
    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/listings", response_model=ListingPage)
    def listings(
        session: DbSession,
        make: Annotated[str | None, Query(max_length=64)] = None,
        model: Annotated[str | None, Query(max_length=96)] = None,
        region: Annotated[str | None, Query(max_length=48)] = None,
        city: Annotated[str | None, Query(max_length=96)] = None,
        source: Annotated[Literal["autoria", "olx"] | None, Query()] = None,
        fuel: Annotated[str | None, Query(max_length=16)] = None,
        gearbox: Annotated[Literal["manual", "automatic"] | None, Query()] = None,
        body: Annotated[str | None, Query(max_length=16)] = None,
        year_min: Annotated[int | None, Query(ge=1950, le=2100)] = None,
        year_max: Annotated[int | None, Query(ge=1950, le=2100)] = None,
        price_min: Annotated[int | None, Query(ge=0)] = None,
        price_max: Annotated[int | None, Query(ge=0)] = None,
        km_max: Annotated[int | None, Query(ge=0)] = None,
        no_accident: bool = False,
        sort: SortKey = "new",
        limit: Annotated[int, Query(ge=1, le=100)] = 24,
        offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    ) -> ListingPage:
        flt = ListingFilter(
            seen_since=active_since(),
            make=make, model=model, region=region, city=city, source=source, fuel=fuel,
            gearbox=gearbox, body=body, year_min=year_min, year_max=year_max,
            price_min=price_min, price_max=price_max, km_max=km_max, no_accident=no_accident,
        )  # fmt: skip
        total, rows = search(session, flt, sort, limit, offset)
        return ListingPage(total=total, items=[ListingOut.model_validate(row) for row in rows])

    @app.get("/api/listings/{key}/prices", response_model=list[PricePointOut])
    def price_history(
        key: Annotated[str, Path(max_length=64)], session: DbSession
    ) -> list[PricePointOut]:
        row = session.scalar(select(ListingRow).where(ListingRow.key == key))
        if row is None:
            raise HTTPException(status_code=404, detail="listing not found")
        return [PricePointOut.model_validate(point) for point in row.prices]

    @app.get("/api/stats/{group_by}", response_model=list[GroupOut])
    def stats(
        group_by: GroupBy,
        session: DbSession,
        min_count: Annotated[int, Query(ge=1, le=1000)] = 1,
    ) -> list[GroupOut]:
        rows = ListingRepository(session).active(active_since())
        attribute = "model" if group_by == "model" else group_by

        def key(row: ListingRow) -> str | None:
            value = getattr(row, attribute)
            if group_by == "model":
                return f"{row.make} {value}"
            return str(value) if value is not None else None

        return [GroupOut(**asdict(group)) for group in group_prices(rows, key, min_count)]

    @app.get("/api/runs", response_model=list[RunOut])
    def runs(session: DbSession) -> list[RunOut]:
        return [RunOut.model_validate(run) for run in ListingRepository(session).recent_runs()]

    return app
