"""AUTO.RIA search pages: cars are cards inside the server-rendered Pinia store."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from typing import Any
from urllib.parse import urlencode

from carscope.domain import normalize as norm
from carscope.domain.description import parse_age, parse_specs, word_codes
from carscope.domain.listing import Listing, Source
from carscope.sources.base import Page, ParseError, Walk
from carscope.sources.embedded_json import object_after

BASE_URL = "https://auto.ria.com/uk/search/"
PAGE_SIZE = 100
# A run that resumes mid-catalogue first re-reads this many newest pages, so new ads
# reach the dashboard the same day even while the full sweep takes more than one run.
FRESH_PAGES = 40
_LINK_RE = re.compile(r"/auto_(?P<make>[^_/]+)_(?P<model>[^/]+)_(?P<id>\d+)\.html")
_YEAR_RE = re.compile(r"\s(?P<year>(19|20)\d{2})\s*$")


class AutoRiaSource:
    source = Source.AUTORIA

    def __init__(self) -> None:
        self.position = 0

    def page_url(self, page: int) -> str:
        # Newest first: a daily run then picks up the day's new ads instead of the
        # same top-of-search cars every time.
        query = {
            "indexName": "auto",
            "categories.main.id": 1,
            "page": page,
            "size": PAGE_SIZE,
            "sort[0].order": "dates.created.desc",
        }
        return f"{BASE_URL}?{urlencode(query)}"

    def walk(self, resume: int = 0) -> Walk:
        """Every result page, newest first, up to the last one.

        Past the last page the site redirects to the first one instead of returning an empty
        page, so the end comes from the result count that every page reports.

        The catalogue is a few thousand pages, more than one run can read politely.
        ``resume`` continues an unfinished sweep after a short pass over the newest pages.
        """
        start = resume if resume > FRESH_PAGES else 0
        self.position = start  # kept if the run stops during the fresh pass
        if start:
            for page in range(FRESH_PAGES):
                result = yield self.page_url(page)
                if result is not None and _is_last(page, result):
                    break
            if result is not None and _is_last(start - 1, result):
                self.position = 0  # nothing left: ads were removed since the last run
                return
        page = start
        while True:
            self.position = page
            result = yield self.page_url(page)
            if result is not None and _is_last(page, result):
                self.position = 0  # the sweep is complete: the next run starts over
                return
            page += 1

    def parse(self, html: str, rates_to_uah: Mapping[str, float]) -> list[Listing]:
        return self.parse_page(html, rates_to_uah).listings

    def parse_page(self, html: str, rates_to_uah: Mapping[str, float]) -> Page:
        state = object_after(html, "window.__PINIA__ = ")
        if not isinstance(state, dict) or "page" not in state:
            raise ParseError("AUTO.RIA state has no 'page' section")
        listings: dict[str, Listing] = {}
        for card in _cards(state):
            listing = _to_listing(card)
            if listing is not None:
                listings.setdefault(listing.external_id, listing)
        results = (state.get("searchPage") or {}).get("searchResultData") or {}
        return Page(list(listings.values()), total=_positive_int(results.get("count")))


def _is_last(page: int, result: Page) -> bool:
    if not result.listings:
        return True
    return result.total is not None and (page + 1) * PAGE_SIZE >= result.total


def _cards(node: Any) -> Iterator[dict[str, Any]]:
    """Walk the page tree: the layout nests cards at varying depths between releases."""
    if isinstance(node, dict):
        link = node.get("link")
        if isinstance(link, str) and "/auto_" in link and isinstance(node.get("price"), dict):
            yield node
            return
        for value in node.values():
            yield from _cards(value)
    elif isinstance(node, list):
        for value in node:
            yield from _cards(value)


def _to_listing(card: dict[str, Any]) -> Listing | None:
    match = _LINK_RE.search(card["link"])
    if match is None:
        return None
    title = str((card.get("title") or {}).get("content") or "").strip()
    year_match = _YEAR_RE.search(f" {title}")
    year = int(year_match.group("year")) if year_match else None
    make = norm.canonical_make(match.group("make"))
    model = _model_from_title(title, make) or norm.canonical_model(match.group("model"))

    info = _basic_info(card.get("basicInfo") or [])
    fuel_text, _, engine_text = (info.get("ic_16_fuel") or "").partition(",")
    fuel = norm.parse_fuel(fuel_text)
    gearbox = norm.parse_gearbox(info.get("ic_16_automat"))
    if fuel is norm.Fuel.ELECTRIC and gearbox is None:
        # EVs have a single-speed reduction gear; buyers filter them as automatic.
        gearbox = norm.Gearbox.AUTOMATIC
    city, region = norm.split_city(info.get("ic_16_location"))
    photos = card.get("photos") or []
    first_photo = photos[0] if photos else {}
    price = card.get("price") or {}
    specs = parse_specs(card.get("subtitle"))
    label_text = " ".join(_texts(card.get("labels") or [])).lower()

    return Listing(
        source=Source.AUTORIA,
        external_id=match.group("id"),
        url=card["link"],
        title=title,
        make=make,
        model=model,
        make_slug=norm.slugify(make),
        model_slug=norm.model_key(model),
        year=year,
        price_usd=_positive_int(price.get("USD")),
        price_uah=_positive_int(price.get("UAH")),
        mileage_km=norm.parse_mileage_km(info.get("ic_16_speedometer")),
        fuel=fuel,
        # EV cards put battery capacity (kWh) where engine volume normally is.
        engine_l=norm.first_number(engine_text) if "л" in engine_text else None,
        gearbox=gearbox,
        body=norm.parse_body(str(first_photo.get("alt") or "")),
        city=city,
        region=region,
        accident=True if "дтп" in label_text else None,
        photo_url=(first_photo.get("formats") or {}).get("middle") or first_photo.get("src"),
        age=parse_age(card.get("publishTime")),
        generation=specs.generation,
        power_hp=specs.power_hp,
        trim=specs.trim,
        drivable=False if "не на ходу" in label_text else None,
        words=word_codes((card.get("description") or {}).get("content")),
    )


def _basic_info(items: list[dict[str, Any]]) -> dict[str, str]:
    """Icon style names identify the field ("ic_16_fuel" -> "Бензин, 2 л")."""
    result: dict[str, str] = {}
    for item in items:
        style = ((item.get("icon") or {}).get("data") or {}).get("style")
        content = item.get("content")
        if isinstance(style, str) and isinstance(content, str):
            result[style] = content
    # Icon names vary with the value (an EV shows a battery instead of a fuel pump),
    # so fold the variants into the keys the parser reads.
    for style, content in list(result.items()):
        if style in {"ic_16_battery", "ic_16_hybrid"}:
            result.setdefault("ic_16_fuel", content)
        elif style == "ic_16_transmission" and norm.parse_gearbox(content) is not None:
            result["ic_16_automat"] = content
    return result


def _texts(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        if node.get("type") == "Text" and isinstance(node.get("content"), str):
            yield node["content"]
        for value in node.values():
            yield from _texts(value)
    elif isinstance(node, list):
        for value in node:
            yield from _texts(value)


def _model_from_title(title: str, make: str) -> str | None:
    """ "BMW 5 Series 2017" -> "5 Series"; the title keeps the site's model spelling."""
    without_year = _YEAR_RE.sub("", f" {title}").strip()
    if without_year.lower().startswith(make.lower() + " "):
        model = without_year[len(make) :].strip()
        return model or None
    return None


def _positive_int(value: object) -> int | None:
    if isinstance(value, (int, float)) and value > 0:
        return int(value)
    return None
