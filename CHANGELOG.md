# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed
- The AUTO.RIA crawl now stops at the last result page. The site redirects later pages to the first one, so
  the crawler kept re-reading it until the time budget ran out and never finished a sweep.

## [0.3.0] - 2026-12-16

### Added
- Market history tab: how much value each model loses per year of age, which models keep it best, a weekly
  price index, and how long ads stay up. The last two appear once enough days have been collected.
- Ad lifetimes use a Kaplan-Meier curve with delayed entry, so ads that are still on sale and ads posted
  before the first crawl are counted correctly. An ad counts as gone only after two full sweeps without it.
- Horsepower, generation, trim, "does not run" label and publication date from AUTO.RIA cards.
- Descriptions, stored only as sets of hashed word stems: no text, numbers or order. They need no extra
  requests, because both sites include them in the search pages.

## [0.2.1] - 2026-12-16

### Fixed
- False price changes: OLX converts dollar prices to hryvnias at its own daily rate, so almost every OLX ad
  looked repriced each day. The adapter now infers that rate from the page and restores the seller's price.
- Small moves caused by exchange rates are no longer stored or shown as price cuts, including in the history
  collected before this version.

## [0.2.0] - 2026-12-14

### Added
- Full crawl: every AUTO.RIA search page (about 300 000 cars) and the whole OLX catalogue, instead of the
  newest 20 pages of each.
- OLX price-band splitting: OLX shows at most 1000 ads per query, so bands with more ads are halved until
  each one fits. Source adapters now plan their crawl as a generator that sees every parsed page.
- Both sources are crawled side by side; `carscope scrape --minutes` stops a run in time to publish.
- Resumable AUTO.RIA sweep: the crawl position is saved, and the next run re-reads the newest pages and then
  continues from there.
- English version of the dashboard: UA/EN switch in the header, `?lang=en` links, saved choice, `<html lang>`,
  romanised cities and villages, English oblast names.

### Changed
- Dashboard data is columnar (`cars.json`, strings stored once) with links, photos and price histories in
  `details/<n>.json` files loaded on demand, so a few hundred thousand cars fit in the browser.
- Faster aggregation for large selections: typed-array sorting, one shared collator, no per-model search.
- The database is kept as an asset of the `database` release instead of a `data` branch.
- `carscope scrape --pages` is optional; without it every page is crawled.
- README is in English only.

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
