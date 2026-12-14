"""Official NBU exchange rates, so OLX prices in UAH/EUR compare with USD prices."""

from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)

NBU_URL = "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange?json"
# Used only when the NBU API is down, so one failed request does not lose a whole run.
FALLBACK_RATES: dict[str, float] = {"USD": 41.5, "EUR": 48.0}


async def fetch_rates(client: httpx.AsyncClient) -> dict[str, float]:
    """Return ``{"USD": uah_per_usd, "EUR": uah_per_eur}``."""
    try:
        response = await client.get(NBU_URL, timeout=15)
        response.raise_for_status()
        rows = response.json()
        rates = {
            str(row["cc"]): float(row["rate"])
            for row in rows
            if isinstance(row, dict) and row.get("cc") in {"USD", "EUR"}
        }
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        logger.warning("NBU rates unavailable (%s), using fallback", exc)
        return dict(FALLBACK_RATES)
    if not all(rates.get(code, 0) > 0 for code in ("USD", "EUR")):
        logger.warning("NBU answer lacks USD/EUR, using fallback")
        return dict(FALLBACK_RATES)
    return rates
