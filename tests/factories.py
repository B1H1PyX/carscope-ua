from __future__ import annotations

from dataclasses import replace
from typing import Any

from carscope.domain.listing import Body, Fuel, Gearbox, Listing, Source


def make_listing(external_id: str = "1", **overrides: Any) -> Listing:
    base = Listing(
        source=Source.AUTORIA,
        external_id=external_id,
        url=f"https://auto.ria.com/uk/auto_bmw_x5_{external_id}.html",
        title="BMW X5 2018",
        make="BMW",
        model="X5",
        make_slug="bmw",
        model_slug="x5",
        year=2018,
        price_usd=30_000,
        price_uah=1_200_000,
        mileage_km=120_000,
        fuel=Fuel.DIESEL,
        engine_l=3.0,
        gearbox=Gearbox.AUTOMATIC,
        body=Body.SUV,
        city="Київ",
        region="Київська",
    )
    return replace(base, **overrides)
