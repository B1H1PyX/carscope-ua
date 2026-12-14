# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-14

### Added
- AUTO.RIA and OLX adapters that read the server-rendered search state (JSON in the page) instead of CSS.
- Polite HTTP client: wildcard-aware robots.txt matcher, per-host delay with jitter, retries on 429/5xx
  with `Retry-After`, honest User-Agent.
- Normalisation of make, model, mileage, fuel, gearbox, body, city and oblast; UAH/EUR to USD at the NBU rate.
- SQLite/SQLAlchemy storage with daily price history and a log of every scrape run.
- Oblast learning: AUTO.RIA cities get their oblast from OLX listings in the same city.
- Cross-posting detection for the same car on both marketplaces.
- `carscope scrape | export | serve` CLI and a read-only FastAPI JSON API.
- React dashboard: filters in the URL, oblast to city drill-down, median prices, price histogram,
  listing grid with price-cut badges and sparklines; light and dark themes; mobile layout.
- GitHub Actions: CI on Python 3.11-3.13 and the dashboard, daily collection to a `data` branch,
  GitHub Pages deployment, Dependabot.
