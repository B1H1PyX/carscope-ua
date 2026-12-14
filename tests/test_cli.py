from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from carscope import cli
from carscope.services.collector import RunReport
from carscope.storage.db import make_engine, make_session_factory
from carscope.storage.repository import ListingRepository
from tests.factories import make_listing

pytestmark = pytest.mark.integration


@pytest.fixture
def db_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    url = f"sqlite:///{tmp_path / 'db' / 'carscope.db'}"
    monkeypatch.setenv("CARSCOPE_DB_URL", url)
    return url


def test_export_command(db_url: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sessions = make_session_factory(make_engine(db_url))
    with sessions.begin() as session:
        ListingRepository(session).upsert([make_listing("1")], datetime.now(UTC))
    out = tmp_path / "out"
    assert cli.main(["export", "--out", str(out)]) == 0
    assert json.loads(capsys.readouterr().out) == {"listings": 1, "cross_posted": 0}
    assert (out / "listings.json").exists()


def test_scrape_command(
    db_url: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[tuple[list[str], int, float]] = []

    async def fake_scrape(names: list[str], pages: int, delay: float) -> list[dict[str, object]]:
        calls.append((names, pages, delay))
        report = RunReport(
            "olx", pages_ok=0, pages_failed=1, seen=0, created=0, price_changes=0, error="x"
        )
        return [{"source": report.source, "pages_ok": report.pages_ok}]

    monkeypatch.setattr(cli, "_scrape", fake_scrape)
    assert cli.main(["scrape", "--source", "olx", "--pages", "3", "--delay", "2"]) == 1
    assert calls == [(["olx"], 3, 2.0)]
    assert json.loads(capsys.readouterr().out)[0]["source"] == "olx"
    with pytest.raises(SystemExit):
        cli.main(["scrape", "--delay", "0.1"])
