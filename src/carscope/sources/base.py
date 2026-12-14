"""Contract every marketplace adapter implements."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from carscope.domain.listing import Listing, Source


class ParseError(ValueError):
    """The page no longer has the structure the adapter expects."""


class MarketplaceSource(Protocol):
    """Builds search-page URLs and turns one page of HTML into listings.

    Parsing is pure (HTML in, listings out) so adapters are tested on saved
    fixtures without network access.
    """

    source: Source

    def page_url(self, page: int) -> str: ...

    def parse(self, html: str, rates_to_uah: Mapping[str, float]) -> list[Listing]: ...
