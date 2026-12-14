# CarScope UA

**Used-car market analytics for Ukraine, built from public AUTO.RIA and OLX listings.**
Аналітика ринку вживаних авто в Україні за публічними оголошеннями AUTO.RIA та OLX.

[![CI](https://github.com/B1H1PyX/carscope-ua/actions/workflows/ci.yml/badge.svg)](https://github.com/B1H1PyX/carscope-ua/actions/workflows/ci.yml)
[![Collect and publish](https://github.com/B1H1PyX/carscope-ua/actions/workflows/collect.yml/badge.svg)](https://github.com/B1H1PyX/carscope-ua/actions/workflows/collect.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-3776ab)
![React](https://img.shields.io/badge/React-19%20%2B%20TypeScript-3178c6)

### 👉 [Open the live dashboard / Відкрити дашборд](https://b1h1pyx.github.io/carscope-ua/)

The dashboard is rebuilt every morning by GitHub Actions with the newest listings. No sign-up, nothing to install.

[English](#english) · [Українська](#українська)

![Dashboard](docs/screenshot.jpg)

---

## English

### What it does

CarScope collects car listings from the two biggest Ukrainian marketplaces, brings them to one schema and
turns them into an analytical dashboard:

- **Filter everything**: make, model, oblast, city or village, year, price, mileage, fuel, gearbox, body type,
  source, "no accident" flag, "price was cut" flag, free-text search. Filters live in the URL, so any view can be
  shared as a link.
- **Drill down by place**: click an oblast to see its cities and villages, click a city to see only its cars.
- **Market numbers for the current selection**: median price with the 25-75% band, median mileage and year,
  price histogram, median price by make / model / year, listings by region and fuel, new listings per day.
- **Price history**: every listing keeps one price point per day, so the dashboard shows price cuts and a
  sparkline on each card.
- **Cross-posting detection**: the same car on both sites is flagged (same make, model, year, mileage band,
  city, price within 5%), not merged.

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
    EX[Exporter<br/>listings.json, market.json]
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

1. **Collect.** `carscope scrape` reads newest-first search pages. Both sites render the page on the server
   and embed the search state as JSON (`window.__PINIA__` on AUTO.RIA, `window.__PRERENDERED_STATE__` on OLX).
   The adapters decode that JSON instead of scraping CSS classes, which survives redesigns far better.
2. **Normalise.** "49 тис. км", "Автомат", "Унiверсал" (with a Latin *i*), "5 серія" and "5 Series" become
   comparable values. UAH and EUR prices are converted to USD at the official NBU rate of the day. AUTO.RIA
   cards have a city but no oblast, so the oblast is learned from OLX listings in the same city.
3. **Store.** Listings are upserted by `source:id`. A price point is written per listing per day, only when
   the price changes. Each run is logged (pages, new listings, price changes, errors).
4. **Publish.** `carscope export` writes compact JSON for the dashboard. The dashboard filters and aggregates
   in the browser, so GitHub Pages is enough to host it. `carscope serve` exposes the same data through a
   JSON API for anyone who wants a backend.

### Responsible scraping

- Every URL is checked against the site's `robots.txt` with a wildcard-aware matcher (RFC 9309). An
  unreachable `robots.txt` means "do not crawl", not "crawl everything".
- At least 3-4 seconds between requests to one host, plus jitter. `429` and `5xx` back off exponentially and
  honour `Retry-After`. A run stops after 3 failed pages in a row.
- The client sends an honest User-Agent with a link to this repository.
- Only vehicle facts, price, city and a photo link are stored. Seller names, phone numbers, licence plates,
  VINs and exact coordinates are dropped during parsing and never reach the database.
- Each card links to the original listing. This is a non-commercial study project, not affiliated with
  AUTO.RIA or OLX.

### Tech stack

| Layer | Tools |
|---|---|
| Collector | Python 3.11+, asyncio, httpx, own robots.txt matcher |
| Storage | SQLAlchemy 2.0 (SQLite by default, any SQL URL via `CARSCOPE_DB_URL`) |
| API | FastAPI, Pydantic v2 |
| Dashboard | React 19, TypeScript, Vite, hand-made SVG charts (no chart library) |
| Quality | pytest (90% coverage), respx, ruff, mypy `--strict`, bandit, pip-audit, Vitest, oxlint |
| Automation | GitHub Actions: CI on 3 Python versions, daily scrape, data branch, Pages deploy, Dependabot |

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

carscope scrape --pages 5             # about a minute, both sources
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

1. restores `carscope.db` from the `data` branch;
2. scrapes the newest listings from both sources;
3. exports the dashboard JSON and saves the database back to the `data` branch (a single force-pushed commit:
   the database itself holds the history);
4. builds the dashboard and deploys it to GitHub Pages.

If a source blocks the run or changes its layout, the step fails softly and the dashboard is still published
with the data collected so far.

### Roadmap

- Real-estate module on the same core: rent and sale, price per m², renovation level.
- Telegram alerts for saved filters ("Toyota RAV4 under $20k in Lviv oblast").
- Fair-price score: compare a listing with similar cars (make, model, year, mileage, region).
- PostgreSQL and a scheduled worker for real-time search.

---

## Українська

### Що це

CarScope збирає оголошення про продаж авто з двох найбільших українських майданчиків, зводить їх до однієї
схеми і показує як аналітичний дашборд:

- **Фільтри на все**: марка, модель, область, місто чи село, рік, ціна, пробіг, паливо, коробка, кузов,
  джерело, «без ДТП», «ціну знижено», пошук за текстом. Фільтри зберігаються в адресі сторінки, тож будь-яку
  вибірку можна надіслати посиланням.
- **Деталізація за місцем**: натисніть область, щоб побачити її міста й села, потім місто, щоб лишити тільки
  його авто.
- **Цифри ринку для поточної вибірки**: медіанна ціна й діапазон 25-75%, медіанний пробіг і рік, розподіл
  цін, медіанна ціна за марками, моделями й роками, кількість оголошень за областями й паливом, нові
  оголошення за днями.
- **Історія цін**: для кожного оголошення зберігається одна ціна на день, тож видно знижки й міні-графік ціни
  на картці.
- **Одне авто на двох сайтах** позначається (та сама марка, модель, рік, пробіг, місто, ціна в межах 5%),
  але не зливається.

### Як це працює

1. **Збір.** `carscope scrape` читає сторінки пошуку, від найновіших. Обидва сайти вбудовують стан пошуку в
   HTML як JSON, тому адаптери читають саме його, а не CSS-класи: так парсер переживає редизайни.
2. **Нормалізація.** «49 тис. км», «Автомат», «Унiверсал» (з латинською *i*), «5 серія» і «5 Series»
   зводяться до однакових значень. Ціни в гривнях і євро перераховуються в долари за курсом НБУ на день збору.
   На AUTO.RIA в картці є місто без області, тому область підтягується з оголошень OLX у тому ж місті.
3. **Збереження.** Оголошення оновлюються за ключем `джерело:id`. Ціна записується раз на день і лише тоді,
   коли змінилася. Кожен запуск записується в журнал: сторінки, нові оголошення, зміни цін, помилки.
4. **Публікація.** `carscope export` пише компактний JSON для дашборду. Фільтрація й підрахунки йдуть у
   браузері, тому вистачає GitHub Pages. `carscope serve` віддає ті самі дані через JSON API.

### Етичний збір даних

- Кожна адреса перевіряється за `robots.txt` сайту (з підтримкою `*` і `$`). Якщо `robots.txt` недоступний,
  збирач нічого не завантажує з цього сайту.
- Між запитами до одного сайту щонайменше 3-4 секунди з випадковою добавкою. На `429` і `5xx` збирач чекає
  дедалі довше й поважає `Retry-After`. Після 3 невдалих сторінок поспіль запуск зупиняється.
- Збирач чесно називає себе в User-Agent і дає посилання на цей репозиторій.
- Зберігаються тільки характеристики авто, ціна, місто й посилання на фото. Імена й телефони продавців,
  номерні знаки, VIN і точні координати відкидаються ще під час розбору й не потрапляють у базу.
- Кожна картка веде на оригінальне оголошення. Це некомерційний навчальний проєкт, не пов'язаний з AUTO.RIA
  чи OLX.

### Запуск локально

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
carscope scrape --pages 5
carscope export --out web/public/data
cd web && npm install && npm run dev   # http://localhost:5173
```

### Щоденне оновлення

GitHub Actions щодня о 04:17 UTC відновлює базу з гілки `data`, збирає нові оголошення, зберігає базу назад,
перебудовує дашборд і публікує його на GitHub Pages. Якщо якийсь сайт заблокує запуск, дашборд однаково
оновиться з уже зібраними даними.

### Плани

- Модуль нерухомості на тому ж ядрі: оренда й продаж, ціна за м², рівень ремонту.
- Сповіщення в Telegram за збереженими фільтрами.
- Оцінка «чесності ціни»: порівняння з подібними авто (марка, модель, рік, пробіг, регіон).

## License

All rights reserved. The code is published for review as a portfolio project.
