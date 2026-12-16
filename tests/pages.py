"""Builders of synthetic marketplace pages with the same structure as the real ones.

Real pages are not stored in the repository: they contain sellers' personal data.
"""

from __future__ import annotations

import json
from typing import Any


def autoria_card(
    ad_id: int,
    *,
    make: str = "bmw",
    model: str = "5-series",
    title: str = "BMW 5 Series 2017",
    usd: int = 24600,
    uah: int = 1_119_054,
    info: list[tuple[str, str]] | None = None,
    alt: str = "Седан BMW 5 Series 2017 в Києві",
    labels: list[str] | None = None,
    description: str = "",
    subtitle: str | None = None,
    published: str | None = None,
) -> dict[str, Any]:
    info = info or [
        ("ic_16_speedometer", "265 тис. км"),
        ("ic_16_automat", "Автомат"),
        ("ic_16_fuel", "Дизель, 3 л"),
        ("ic_16_location", "Київ"),
    ]
    return {
        "id": ad_id,
        "type": "Auto",
        "link": f"https://auto.ria.com/uk/auto_{make}_{model}_{ad_id}.html",
        "title": {"content": title},
        "subtitle": subtitle,
        "description": {"content": description},
        "publishTime": published,
        "price": {"UAH": uah, "USD": usd},
        "photos": [
            {
                "src": f"https://cdn.example/{ad_id}.webp",
                "alt": alt,
                "formats": {"middle": f"https://cdn.example/{ad_id}m.webp"},
            }
        ],
        "basicInfo": [
            {"icon": {"data": {"style": style}}, "content": content} for style, content in info
        ],
        "labels": [
            {"type": "BadgeTemplate", "elements": [{"type": "Text", "content": text}]}
            for text in labels or []
        ],
    }


def autoria_page(cards: list[dict[str, Any]], total: int | None = None) -> str:
    state = {
        "page": {"structures": {"/uk/search/": {"templates": [{"component": {"list": cards}}]}}},
        "searchPage": {"searchResultData": {"count": total}},
    }
    return f"<html><script>window.cacheState = false;\n window.__PINIA__ = {json.dumps(state)};</script></html>"


def olx_ad(
    ad_id: int,
    *,
    category_id: int = 973,
    model: tuple[str, str] = ("5 серія", "5-series"),
    year: str = "2015",
    mileage_thousands: str = "180",
    price: tuple[float, str] | None = (14500, "USD"),
    city: str = "Гайсин",
    region: str = "Вінницька область",
    fuel: str = "Дизель",
    gearbox: str = "Автоматична",
    body: str = "Унiверсал",
    status: str = "active",
    display: str | None = None,
) -> dict[str, Any]:
    params = [
        {"key": "model", "value": model[0], "normalizedValue": model[1]},
        {"key": "motor_year", "value": year, "normalizedValue": year},
        {"key": "motor_mileage_thou", "value": f"{mileage_thousands} тис.км.", "normalizedValue": mileage_thousands},
        {"key": "fuel_type", "value": fuel, "normalizedValue": "x"},
        {"key": "transmission_type", "value": gearbox, "normalizedValue": "546"},
        {"key": "car_body", "value": body, "normalizedValue": "x"},
        {"key": "motor_engine_size_litre", "value": "2 л.", "normalizedValue": "2"},
        {"key": "license_plate", "value": "AA0000AA", "normalizedValue": "AA0000AA"},
    ]  # fmt: skip
    return {
        "id": ad_id,
        "title": "Продам авто",
        "status": status,
        "url": f"https://www.olx.ua/d/uk/obyavlenie/car-ID{ad_id}.html",
        "category": {"id": category_id},
        "params": params,
        "price": {
            "displayValue": display,
            "regularPrice": {"value": price[0], "currencyCode": price[1]} if price else None,
        },
        "location": {"cityName": city, "regionName": region},
        "photos": [f"https://img.example/{ad_id}/image;s=1000x800"],
        "createdTime": "2026-12-01T10:00:00+02:00",
        "user": {"name": "+380000000000"},
    }


def olx_page(ads: list[dict[str, Any]], total: int | None = None) -> str:
    state = {
        "listing": {
            "listing": {
                "ads": ads,
                "totalPages": 1,
                "totalElements": len(ads) if total is None else total,
            }
        },
        "categories": {"list": {"973": {"name": "BMW"}, "1023": {"name": "Hyundai"}}},
    }
    encoded = json.dumps(json.dumps(state, ensure_ascii=False), ensure_ascii=False)
    return f"<html><script>window.__PRERENDERED_STATE__= {encoded};\n</script></html>"
