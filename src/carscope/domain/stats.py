"""Pure statistics used by the exporter and the API (no numpy needed at this size)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence


def percentile(sorted_values: Sequence[float], share: float) -> float | None:
    """Linear-interpolated percentile of an already sorted sequence (share in 0..1)."""
    if not sorted_values:
        return None
    if not 0.0 <= share <= 1.0:
        raise ValueError("share must be between 0 and 1")
    position = (len(sorted_values) - 1) * share
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    fraction = position - lower
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * fraction


def summary(values: Iterable[float | None]) -> dict[str, float | int | None]:
    """Count, median and the 25-75% band: the middle of the market, not its outliers."""
    clean = sorted(value for value in values if value is not None)
    return {
        "count": len(clean),
        "p25": percentile(clean, 0.25),
        "median": percentile(clean, 0.5),
        "p75": percentile(clean, 0.75),
    }


def trim_outliers(values: Sequence[float], low: float = 0.01, high: float = 0.99) -> list[float]:
    """Drop the extreme 1% on each side: typos like 1 USD or 9 999 999 USD skew medians."""
    clean = sorted(values)
    if len(clean) < 20:
        return clean
    lower = percentile(clean, low)
    upper = percentile(clean, high)
    if lower is None or upper is None:  # pragma: no cover - list is non-empty here
        return clean
    return [value for value in clean if lower <= value <= upper]
