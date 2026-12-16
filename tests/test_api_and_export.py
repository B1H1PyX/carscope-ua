from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from carscope.api.app import create_app
from carscope.domain.listing import Fuel, Gearbox, Source
from carscope.services.exporter import export
from carscope.storage.history import HistoryRepository
from carscope.storage.models import ScrapeRunRow
from carscope.storage.repository import ListingRepository
from tests.factories import make_listing

pytestmark = pytest.mark.integration


@pytest.fixture
def seeded(sessions: sessionmaker[Session]) -> sessionmaker[Session]:
    now = datetime.now(UTC)
    cars = [
        make_listing("1", price_usd=30_000, year=2018),
        make_listing("2", make="Audi", make_slug="audi", model="A6", model_slug="a6",
                     price_usd=18_000, year=2014, fuel=Fuel.PETROL, region="Львівська", city="Львів"),
        make_listing("3", source=Source.OLX, price_usd=28_500, mileage_km=121_000),
        make_listing("4", price_usd=7_000, year=2008, gearbox=Gearbox.MANUAL, accident=True),
    ]  # fmt: skip
    with sessions.begin() as session:
        repo = ListingRepository(session)
        repo.upsert(cars, now - timedelta(days=1))
        repo.upsert([make_listing("1", price_usd=28_000, year=2018)], now)
        repo.add_run(ScrapeRunRow(source="autoria", started_at=now, finished_at=now, pages_ok=1,
                                  pages_failed=0, seen=4, created=4, price_changes=1))  # fmt: skip
    return sessions


def test_listing_filters_and_sort(seeded: sessionmaker[Session]) -> None:
    client = TestClient(create_app(seeded))
    body = client.get("/api/listings", params={"make": "bmw", "sort": "price"}).json()
    assert body["total"] == 3
    assert [item["price_usd"] for item in body["items"]] == [7_000, 28_000, 28_500]

    def total(**params: object) -> int:
        return int(client.get("/api/listings", params=params).json()["total"])

    assert total(region="Львівська") == 1
    assert total(city="львів") == 1
    assert total(source="olx") == 1
    assert total(gearbox="manual") == 1
    assert total(no_accident=True) == 3
    assert total(year_min=2010, price_max=20_000) == 1
    assert total(km_max=120_000) == 3
    assert client.get("/api/listings", params={"limit": 500}).status_code == 422
    assert client.get("/api/listings", params={"source": "ebay"}).status_code == 422


def test_prices_stats_runs_health(seeded: sessionmaker[Session]) -> None:
    client = TestClient(create_app(seeded, cors_origins=["https://example.github.io"]))
    assert client.get("/api/health").json()["status"] == "ok"
    prices = client.get("/api/listings/autoria:1/prices").json()
    assert [point["price_usd"] for point in prices][-1] == 28_000
    assert client.get("/api/listings/autoria:404/prices").status_code == 404
    makes = client.get("/api/stats/make").json()
    assert makes[0] == {
        "key": "BMW",
        "count": 3,
        "median_usd": 28_000.0,
        "p25_usd": 17_500.0,
        "p75_usd": 28_250.0,
    }
    models = client.get("/api/stats/model", params={"min_count": 2}).json()
    assert [m["key"] for m in models] == ["BMW X5"]
    assert client.get("/api/stats/colour").status_code == 422
    assert client.get("/api/runs").json()[0]["created"] == 4


def test_export_writes_dashboard_files(seeded: sessionmaker[Session], tmp_path: Path) -> None:
    with seeded.begin() as session:
        result = export(ListingRepository(session), HistoryRepository(session), tmp_path)
    assert result == {"listings": 4, "cross_posted": 2}
    cars = json.loads((tmp_path / "cars.json").read_text("utf-8"))
    details = json.loads((tmp_path / "details" / "0.json").read_text("utf-8"))
    assert cars["count"] == len(details) == 4
    columns = cars["columns"]
    rows = {
        f"{cars['sources'][columns['src'][i]]}:{details[i][0].split('_')[-1].split('.')[0]}": {
            name: column[i] for name, column in columns.items()
        }
        | {"hist": details[i][2], "url": details[i][0]}
        for i in range(cars["count"])
    }
    assert rows["autoria:1"]["drop"] == 2_000
    assert rows["autoria:1"]["hist"] == [30_000, 28_000]
    assert rows["autoria:1"]["url"] == "bmw_x5_1.html"  # the shared prefix is stripped
    assert rows["olx:3"]["flags"] & 2  # cross-posted
    assert rows["autoria:2"]["hist"] is None
    assert cars["makes"][columns["make"][0]] == "BMW"
    model = columns["model"][0]
    assert (cars["models"][model], cars["model_slugs"][model]) == ("X5", "x5")
    assert set(columns["y"]) <= {-1, *range(1990, 2030)}
    market = json.loads((tmp_path / "market.json").read_text("utf-8"))
    assert market["total"] == 4
    assert market["by_source"] == {"autoria": 3, "olx": 1}
    assert market["makes"][0]["key"] == "BMW"
    assert market["runs"][0]["seen"] == 4
    assert not list(tmp_path.glob("*.tmp")) and not (tmp_path / "details.tmp").exists()
