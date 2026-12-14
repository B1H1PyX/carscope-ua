"""Command line entry point: ``carscope scrape | export | serve``."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
from dataclasses import asdict
from pathlib import Path

import httpx

from carscope.services.collector import Collector
from carscope.services.exporter import export
from carscope.services.rates import fetch_rates
from carscope.sources.autoria import AutoRiaSource
from carscope.sources.base import MarketplaceSource
from carscope.sources.http import PoliteClient
from carscope.sources.olx import MAX_PAGE, OlxSource
from carscope.storage.db import make_engine, make_session_factory
from carscope.storage.repository import ListingRepository

SOURCES: dict[str, type[AutoRiaSource] | type[OlxSource]] = {
    "autoria": AutoRiaSource,
    "olx": OlxSource,
}


async def _scrape(names: list[str], pages: int, delay: float) -> list[dict[str, object]]:
    sessions = make_session_factory(make_engine())
    async with httpx.AsyncClient() as plain:
        rates = await fetch_rates(plain)
    reports = []
    async with PoliteClient(min_delay=delay) as client:
        collector = Collector(client, sessions)
        for name in names:
            source: MarketplaceSource = SOURCES[name]()
            limit = min(pages, MAX_PAGE) if name == "olx" else pages
            report = await collector.run(source, limit, rates)
            reports.append(asdict(report))
    return reports


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="carscope", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    scrape = sub.add_parser("scrape", help="collect listings from the marketplaces")
    scrape.add_argument("--source", choices=[*SOURCES, "all"], default="all")
    scrape.add_argument("--pages", type=int, default=10, help="search pages per source")
    scrape.add_argument("--delay", type=float, default=3.0, help="seconds between requests")

    exp = sub.add_parser("export", help="write dashboard JSON files")
    exp.add_argument("--out", type=Path, default=Path("web/public/data"))

    serve = sub.add_parser("serve", help="run the JSON API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)

    args = parser.parse_args(argv)
    logging.basicConfig(
        level=os.environ.get("CARSCOPE_LOG", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if args.command == "scrape":
        if args.pages < 1 or args.delay < 1.0:
            parser.error("--pages must be >= 1 and --delay >= 1 second")
        names = list(SOURCES) if args.source == "all" else [args.source]
        reports = asyncio.run(_scrape(names, args.pages, args.delay))
        print(json.dumps(reports, ensure_ascii=False, indent=2))
        return 0 if any(int(str(r["pages_ok"])) for r in reports) else 1

    sessions = make_session_factory(make_engine())
    if args.command == "export":
        with sessions.begin() as session:
            result = export(ListingRepository(session), args.out)
        print(json.dumps(result))
        return 0

    import uvicorn

    from carscope.api.app import create_app

    origins = [o for o in os.environ.get("CARSCOPE_CORS", "").split(",") if o]
    uvicorn.run(create_app(sessions, origins), host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
