"""Recovers the seller's dollar price from OLX, which only shows converted hryvnias.

An ad listed at $2800 reaches us as "126 614.35 грн.": OLX converts it at its own daily
rate and hides the original currency. Dividing by the NBU rate gives $2793 today and
$2796 tomorrow, which looks like a price change. Sellers pick round dollar prices
though, so the rate that turns most amounts on a page into round dollars is OLX's rate.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

# OLX and NBU rates differ by a fraction of a percent; anything further is a coincidence.
MAX_RATE_GAP = 0.015
ROUND_USD = 10
TOLERANCE_UAH = 0.5
MIN_SUPPORT = 5
_AMOUNT_RE = re.compile(r"\d[\d\s\u00a0\u202f]*(?:[.,]\d{1,2})?")


def display_amount(text: object) -> float | None:
    """Amount with kopecks from "126 614.35 грн." (the numeric field drops them)."""
    match = _AMOUNT_RE.search(text) if isinstance(text, str) else None
    if match is None:
        return None
    return float(re.sub(r"\s", "", match.group()).replace(",", "."))


def original_usd(amount_uah: float, rate: float) -> int | None:
    """The round dollar price behind ``amount_uah``, or None when it was not in dollars."""
    if amount_uah == int(amount_uah):
        return None  # no kopecks: the seller typed hryvnias
    dollars = round(amount_uah / rate / ROUND_USD) * ROUND_USD
    if dollars > 0 and abs(amount_uah - dollars * rate) <= TOLERANCE_UAH:
        return dollars
    return None


def infer_rate(amounts_uah: Sequence[float], nbu_rate: float) -> float | None:
    """OLX's UAH/USD rate for one page, or None when too few prices agree on one."""
    converted = [amount for amount in amounts_uah if amount != int(amount)]
    best: tuple[int, float] | None = None
    for amount in converted:
        dollars = round(amount / nbu_rate / 50) * 50
        if dollars == 0:
            continue
        rate = amount / dollars
        if abs(rate / nbu_rate - 1) > MAX_RATE_GAP:
            continue
        support = sum(original_usd(other, rate) is not None for other in converted)
        if best is None or support > best[0]:
            best = (support, rate)
    if best is None or best[0] < max(MIN_SUPPORT, len(converted) / 2):
        return None
    return best[1]
