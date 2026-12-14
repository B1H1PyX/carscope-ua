"""Contract every marketplace adapter implements."""

from __future__ import annotations

from collections.abc import Generator, Mapping
from dataclasses import dataclass, field
from typing import Protocol

from carscope.domain.listing import Listing, Source


class ParseError(ValueError):
    """The page no longer has the structure the adapter expects."""


@dataclass(frozen=True, slots=True)
class Page:
    """One parsed search page.

    ``total`` is the number of results the site reports for the whole query, when it
    reports one. Adapters use it to split queries that a site caps (OLX stops at 1000).
    """

    listings: list[Listing] = field(default_factory=list)
    total: int | None = None


# A crawl plan: yields URLs, receives each fetched page back (None when it failed).
Walk = Generator[str, Page | None, None]


class MarketplaceSource(Protocol):
    """Plans which search pages to visit and turns one page of HTML into listings.

    Parsing is pure (HTML in, listings out) so adapters are tested on saved
    fixtures without network access. The plan is a generator so it can react to
    what it sees: stop at the last page, or split a query that has too many results.
    """

    source: Source
    # Page the crawl was on when it stopped; ``walk(resume=position)`` continues there.
    # 0 once the whole catalogue has been read.
    position: int

    def walk(self, resume: int = 0) -> Walk: ...

    def parse_page(self, html: str, rates_to_uah: Mapping[str, float]) -> Page: ...
