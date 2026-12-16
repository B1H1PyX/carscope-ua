"""OLX "Легкові автомобілі" pages: ads live in ``window.__PRERENDERED_STATE__``."""

from __future__ import annotations

import itertools
import math
from collections.abc import Mapping
from datetime import datetime
from typing import Any
from urllib.parse import urlencode

from carscope.domain import normalize as norm
from carscope.domain.description import word_codes
from carscope.domain.listing import Listing, Source
from carscope.sources.base import Page, ParseError, Walk
from carscope.sources.embedded_json import string_encoded_object
from carscope.sources.olx_prices import display_amount, infer_rate, original_usd

BASE_URL = "https://www.olx.ua/uk/transport/legkovye-avtomobili/"
# OLX serves at most 25 pages (1000 ads) per query; deeper pages repeat the last one.
MAX_PAGE = 25
CAP = 1000
ADS_PER_PAGE = 40
# Starting price bands in UAH. A band with more than CAP ads is halved until it fits,
# so every car is reachable even though one query only shows 1000 of them.
SEED_BANDS = (0, 40_000, 100_000, 200_000, 400_000, 800_000, 1_600_000, 3_200_000, 1_000_000_000)


class OlxSource:
    source = Source.OLX
    # The OLX catalogue fits in one run, so every run starts from the first band.
    position = 0

    def page_url(
        self, page: int, price_from: int | None = None, price_to: int | None = None
    ) -> str:
        if page < 0 or page >= MAX_PAGE:
            raise ValueError(f"OLX pages are 0..{MAX_PAGE - 1}")
        # Newest first, as for AUTO.RIA; OLX numbers pages from 1.
        query = {"search[order]": "created_at:desc"}
        if price_from is not None:
            query["search[filter_float_price:from]"] = str(price_from)
        if price_to is not None:
            query["search[filter_float_price:to]"] = str(price_to)
        if page:
            query["page"] = str(page + 1)
        return f"{BASE_URL}?{urlencode(query)}"

    def walk(self, resume: int = 0) -> Walk:
        """Visit every price band, halving any band that OLX would cut at 1000 ads.

        ``resume`` is ignored: the whole OLX catalogue fits in one run.
        """
        bands = list(itertools.pairwise(SEED_BANDS))[::-1]
        while bands:
            low, high = bands.pop()
            first = yield self.page_url(0, low, high - 1)
            if first is None or first.total is None:
                continue  # the probe failed: the collector has logged it, move on
            if first.total >= CAP and high - low > 1:
                middle = (low + high) // 2
                bands += [(middle, high), (low, middle)]
                continue
            pages = min(MAX_PAGE, math.ceil(first.total / ADS_PER_PAGE))
            for page in range(1, pages):
                result = yield self.page_url(page, low, high - 1)
                if result is not None and not result.listings:
                    break

    def parse(self, html: str, rates_to_uah: Mapping[str, float]) -> list[Listing]:
        return self.parse_page(html, rates_to_uah).listings

    def parse_page(self, html: str, rates_to_uah: Mapping[str, float]) -> Page:
        state = string_encoded_object(html, "__PRERENDERED_STATE__")
        try:
            listing_state = state["listing"]["listing"]
            ads = listing_state["ads"]
            categories = state["categories"]["list"]
        except (KeyError, TypeError) as exc:
            raise ParseError(f"OLX state layout changed: {exc}") from exc
        amounts = [_exact_uah(ad) for ad in ads]
        olx_rate = infer_rate(
            [amount for amount in amounts if amount is not None], rates_to_uah.get("USD", 0.0)
        )
        listings: dict[str, Listing] = {}
        for ad in ads:
            listing = _to_listing(ad, categories, rates_to_uah, olx_rate)
            if listing is not None:
                listings.setdefault(listing.external_id, listing)
        total = listing_state.get("totalElements")
        return Page(list(listings.values()), total if isinstance(total, int) else None)


def _to_listing(
    ad: dict[str, Any],
    categories: Mapping[str, Any],
    rates_to_uah: Mapping[str, float],
    olx_rate: float | None,
) -> Listing | None:
    if ad.get("status") not in (None, "active"):
        return None
    category = categories.get(str((ad.get("category") or {}).get("id")), {})
    make_name = category.get("name")
    if not isinstance(make_name, str) or not make_name:
        return None
    params = {
        param["key"]: param
        for param in ad.get("params") or []
        if isinstance(param, dict) and "key" in param
    }

    def value(key: str) -> str | None:
        param = params.get(key)
        return str(param["value"]) if param and param.get("value") is not None else None

    def normalized(key: str) -> str | None:
        param = params.get(key)
        raw = param.get("normalizedValue") if param else None
        return str(raw) if isinstance(raw, (str, int, float)) else None

    make = norm.canonical_make(make_name)
    model = _model_name(value("model"))
    model_slug = norm.model_key(normalized("model") or model)
    year_text = normalized("motor_year")
    mileage_thousands = norm.first_number(normalized("motor_mileage_thou"))
    location = ad.get("location") or {}
    regular = (ad.get("price") or {}).get("regularPrice") or {}
    amount = regular.get("value")
    currency = str(regular.get("currencyCode") or "UAH")
    amount_number = float(amount) if isinstance(amount, (int, float)) else None
    price_usd = norm.to_usd(amount_number, currency, rates_to_uah)
    exact_uah = _exact_uah(ad)
    if olx_rate is not None and exact_uah is not None:
        price_usd = original_usd(exact_uah, olx_rate) or price_usd
    photos = ad.get("photos") or []

    return Listing(
        source=Source.OLX,
        external_id=str(ad["id"]),
        url=str(ad["url"]),
        title=str(ad.get("title") or "").strip(),
        make=make,
        model=model,
        make_slug=norm.slugify(make),
        model_slug=_SLUG_ALIASES.get(model_slug, model_slug),
        year=int(year_text) if year_text and year_text.isdigit() else None,
        price_usd=price_usd,
        price_uah=norm.to_uah(amount_number, currency, rates_to_uah),
        mileage_km=int(mileage_thousands * 1000) if mileage_thousands is not None else None,
        fuel=norm.parse_fuel(value("fuel_type")),
        engine_l=norm.first_number(normalized("motor_engine_size_litre")),
        gearbox=norm.parse_gearbox(value("transmission_type")),
        body=norm.parse_body(value("car_body")),
        city=location.get("cityName"),
        region=norm.clean_region(location.get("regionName")),
        accident=_accident(normalized("condition"), params),
        photo_url=_photo(str(photos[0])) if photos else None,
        posted_at=_parse_time(ad.get("createdTime")),
        words=word_codes(ad.get("description")),
    )


# OLX slugs that name the same model differently from AUTO.RIA.
_SLUG_ALIASES = {"eseries": "eclass", "cseries": "cclass", "sseries": "sclass"}


def _exact_uah(ad: Mapping[str, Any]) -> float | None:
    price = ad.get("price") or {}
    regular = price.get("regularPrice") or {}
    if regular.get("currencyCode", "UAH") != "UAH":
        return None
    return display_amount(price.get("displayValue"))


def _model_name(raw: str | None) -> str:
    """OLX writes "5 серія" where AUTO.RIA writes "5 Series"; use one spelling."""
    if not raw:
        return "Unknown"
    text = raw.replace(" серія", " Series").replace(" серия", " Series")
    return "Інша" if text.lower() in {"інша", "другие", "інші"} else text


def _accident(condition: str | None, params: Mapping[str, Any]) -> bool | None:
    raw = (params.get("condition") or {}).get("normalizedValue")
    values = raw if isinstance(raw, list) else [condition] if condition else []
    if any(isinstance(item, str) and ("crash" in item or "damaged" in item) for item in values):
        return True
    return None


def _parse_time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _photo(url: str) -> str:
    # Ask the CDN for a card-sized image (about 20 KB) instead of the 1000 px original.
    return url.split(";s=")[0] + ";s=480x360" if ";s=" in url else url
