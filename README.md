# CarScope UA

**Used-car market analytics for Ukraine, built from every public AUTO.RIA and OLX listing.**

[![CI](https://github.com/B1H1PyX/carscope-ua/actions/workflows/ci.yml/badge.svg)](https://github.com/B1H1PyX/carscope-ua/actions/workflows/ci.yml)
[![Collect and publish](https://github.com/B1H1PyX/carscope-ua/actions/workflows/collect.yml/badge.svg)](https://github.com/B1H1PyX/carscope-ua/actions/workflows/collect.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-3776ab)
![React](https://img.shields.io/badge/React-19%20%2B%20TypeScript-3178c6)

### 👉 [Open the live dashboard](https://b1h1pyx.github.io/carscope-ua/)

The dashboard is rebuilt every day by GitHub Actions from a full crawl of both sites. It is available in
Ukrainian and English (switch in the header, or add `?lang=en` to any link). No sign-up, nothing to install.

![Dashboard](docs/screenshot.jpg)

---

### What it does

CarScope collects every car listing from the two biggest Ukrainian marketplaces, brings them to one schema and
turns them into an analytical dashboard:

- **Filter everything**: make, model, oblast, city or village, year, price, mileage, fuel, gearbox, body type,
  source, "no accident" flag, "price was cut" flag, free-text search. Filters live in the URL, so any view can be
  shared as a link.
- **Drill down by place**: click an oblast to see its cities and villages, click a city to see only its cars.
- **Market numbers for the current selection**: median price with the 25-75% band, median mileage and year,
  price histogram, median price by make / model / year, listings by region and fuel, new listings per day.
- **Price history**: every listing keeps one price point per day, so the dashboard shows price cuts and a
  sparkline on each card.
- **Market history**: value lost per year of age for every common model, a weekly price index and the time ads
  stay up.
- **Cross-posting detection**: the same car on both sites is flagged (same make, model, year, mileage band,
  city, price within 5%), not merged.
- **Two languages**: the whole interface is in Ukrainian and English. In English, oblasts get their usual
  names and cities, villages and Cyrillic makes are romanised by the official Ukrainian system (2010).

### How it works

```mermaid
flowchart LR
    subgraph Sources
      A[AUTO.RIA search pages]
      O[OLX search pages]
      N[NBU exchange rates API]
    end
    subgraph Collector["Collector (Python, asyncio)"]
      P[PoliteClient<br/>robots.txt, delays, retries]
      AP[AUTO.RIA adapter]
      OP[OLX adapter]
      NO[Normaliser<br/>one schema, USD prices]
    end
    DB[(SQLite / PostgreSQL<br/>listings, daily prices, runs)]
    EX[Exporter<br/>columnar cars.json,<br/>detail files, market.json]
    API[FastAPI<br/>read-only JSON API]
    WEB[React dashboard<br/>GitHub Pages]

    A --> P
    O --> P
    P --> AP --> NO
    P --> OP --> NO
    N --> NO
    NO --> DB --> EX --> WEB
    DB --> API
```

1. **Collect.** `carscope scrape` walks every search page of both sites, newest first. Both sites render
   the page on the server and embed the search state as JSON (`window.__PINIA__` on AUTO.RIA,
   `window.__PRERENDERED_STATE__` on OLX). The adapters decode that JSON instead of scraping CSS classes, which
   survives redesigns far better.
   - AUTO.RIA pages through the whole catalogue (about 300 000 cars, 100 per page) until a page comes back
     empty. At a polite pace that is more than one daily run, so the position is saved in the database. The
     next run first re-reads the 40 newest pages, so new ads appear the same day, and then continues the
     sweep where the last run stopped.
   - OLX shows at most 1000 ads for any one query. The OLX adapter therefore splits the catalogue into price
     bands, reads the result count of each band and halves any band that would be cut, until every band
     fits. Each adapter is a generator that receives every parsed page back, so this plan reacts to what the
     site returns.
   - Both sites are crawled side by side: they are different hosts with separate request spacing, so this
     halves the run time without adding load to either one. `--minutes` stops a run in time to save and
     publish what it has.
2. **Normalise.** "49 тис. км", "Автомат", "Унiверсал" (with a Latin *i*), "5 серія" and "5 Series" become
   comparable values. UAH and EUR prices are converted to USD at the official NBU rate of the day. OLX
   shows dollar prices only as converted hryvnias, so the adapter infers OLX's rate from the page and restores
   the round price the seller typed. AUTO.RIA
   cards have a city but no oblast, so the oblast is learned from OLX listings in the same city.
3. **Store.** Listings are upserted by `source:id`. A price point is written per listing per day, only when
   the price changes. Each run is logged (pages, new listings, price changes, errors).
   - Each full pass over a site is logged as a sweep. An ad counts as gone only when two sweeps in a row did not
     find it, because ads move between pages while a sweep runs.
   - Descriptions become sets of hashed word stems ([description.py](src/carscope/domain/description.py)). They
     let [CarWorth UA](https://github.com/B1H1PyX/carworth-ua) learn from what sellers write without the public
     database holding their text.
4. **Analyse.** [history.py](src/carscope/domain/history.py) turns the database into market history:
   - *Depreciation* is a log-linear fit of the median price by model year. It compares cars on sale today.
   - *Ad lifetime* is a Kaplan-Meier curve with delayed entry: every ad counts only for the days it was watched.
   - *The price index* compares the same model and year in neighbouring weeks and chains the steps, so a changing
     mix of cars does not look like a price move.
5. **Publish.** `carscope export` writes static files for the dashboard, laid out for a market of a few
   hundred thousand cars:
   - `cars.json` stores each field as a column of small integers, and every repeated string (make, model,
     city, oblast) only once in a lookup list. That is about 55 bytes per car before gzip.
   - Links, photos and price histories go to `details/<n>.json`, 1000 cars per file. The dashboard fetches a
     file only when one of its cars is on screen.
   - The browser filters and aggregates the columns itself, so GitHub Pages is enough to host it.
     `carscope serve` exposes the same data through a JSON API for anyone who wants a backend.

### Responsible scraping

- Every URL is checked against the site's `robots.txt` with a wildcard-aware matcher (RFC 9309). An
  unreachable `robots.txt` means "do not crawl", not "crawl everything".
- At least 3 seconds between requests to one host, plus jitter. `429` and `5xx` back off exponentially and
  honour `Retry-After`. A run stops after 3 failed pages in a row.
- The client sends an honest User-Agent with a link to this repository.
- Only vehicle facts, price, city, a photo link and word codes of the description are stored. Seller names, phone numbers, licence plates,
  VINs and exact coordinates are dropped during parsing and never reach the database.
- Each card links to the original listing. This is a non-commercial study project, not affiliated with
  AUTO.RIA or OLX.

### Tech stack

| Layer | Tools |
|---|---|
| Collector | Python 3.11+, asyncio, httpx, own robots.txt matcher |
| Storage | SQLAlchemy 2.0 (SQLite by default, any SQL URL via `CARSCOPE_DB_URL`) |
| API | FastAPI, Pydantic v2 |
| Dashboard | React 19, TypeScript, Vite, hand-made SVG charts (no chart library), UA/EN i18n |
| Quality | pytest (90% coverage), respx, ruff, mypy `--strict`, bandit, pip-audit, Vitest, oxlint |
| Automation | GitHub Actions: CI on 3 Python versions, daily full crawl, database as a release asset, Pages deploy, Dependabot |

### Project layout

```
src/carscope/
  domain/      listing model, normalisation, statistics, market analytics (pure functions)
  sources/     polite HTTP client, robots.txt matcher, AUTO.RIA and OLX adapters
  storage/     SQLAlchemy models, repository, search filters
  services/    collector (one scrape run), exporter (dashboard JSON), NBU rates
  api/         FastAPI app and schemas
  cli.py       carscope scrape | export | serve
web/           React dashboard (filters, charts, listing grid)
tests/         unit and integration tests on synthetic pages (no network, no personal data)
```

### Run it locally

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'

carscope scrape --pages 5             # a quick sample, about a minute
carscope scrape --minutes 60          # or crawl everything you can in an hour
carscope export --out web/public/data

cd web && npm install && npm run dev  # http://localhost:5173
```

API instead of static files:

```bash
carscope serve --port 8000            # http://127.0.0.1:8000/docs
curl '127.0.0.1:8000/api/listings?make=bmw&price_max=20000&sort=price'
curl '127.0.0.1:8000/api/stats/region'
```

Tests and checks:

```bash
pytest --cov
ruff check src tests && mypy
cd web && npm test && npm run lint && npm run build
```

### Daily update

`.github/workflows/collect.yml` runs every day at 04:17 UTC and on demand:

1. restores `carscope.db` from the assets of the `database` release;
2. crawls both sources for up to 290 minutes: all of OLX, and AUTO.RIA from where the last run stopped;
3. exports the dashboard files and uploads the database back to the release. It is a release asset, not a
   commit: the database is hundreds of megabytes and already holds the full price history;
4. builds the dashboard and deploys it to GitHub Pages.

If a source blocks the run or changes its layout, the step fails softly and the dashboard is still published
with the data collected so far.

### Roadmap

- Real-estate module on the same core: rent and sale, price per m², renovation level.
- Telegram alerts for saved filters ("Toyota RAV4 under $20k in Lviv oblast").
- PostgreSQL and a scheduled worker for real-time search.


## License

All rights reserved. The code is published for review as a portfolio project.
