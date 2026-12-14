from __future__ import annotations

import pytest

from carscope.domain.listing import Body, Fuel, Gearbox, Source
from carscope.sources.autoria import AutoRiaSource
from carscope.sources.base import ParseError
from carscope.sources.olx import OlxSource
from tests.conftest import RATES
from tests.pages import autoria_card, autoria_page, olx_ad, olx_page

pytestmark = pytest.mark.unit


class TestAutoRia:
    def test_parses_card(self) -> None:
        html = autoria_page([autoria_card(40770083, labels=["Був в ДТП"])])
        [car] = AutoRiaSource().parse(html, RATES)
        assert car.source is Source.AUTORIA
        assert car.key == "autoria:40770083"
        assert (car.make, car.model, car.model_slug, car.year) == (
            "BMW",
            "5 Series",
            "5series",
            2017,
        )
        assert (car.price_usd, car.price_uah, car.mileage_km) == (24600, 1_119_054, 265_000)
        assert (car.fuel, car.engine_l, car.gearbox, car.body) == (
            Fuel.DIESEL,
            3.0,
            Gearbox.AUTOMATIC,
            Body.SEDAN,
        )
        assert (car.city, car.region, car.accident) == ("Київ", "Київська", True)
        assert car.photo_url == "https://cdn.example/40770083m.webp"

    def test_electric_car_has_no_engine_volume_and_is_automatic(self) -> None:
        card = autoria_card(
            1, make="tesla", model="model-3", title="Tesla Model 3 2024",
            info=[("ic_16_speedometer", "57 тис. км"), ("ic_16_ev_range", "629 км"),
                  ("ic_16_battery", "Електро, 82 кВт·год"), ("ic_16_location", "Рівне (Рівненська)")],
            alt="Седан Tesla Model 3 2024 в Рівному",
        )  # fmt: skip
        [car] = AutoRiaSource().parse(autoria_page([card]), RATES)
        assert (car.fuel, car.engine_l, car.gearbox) == (Fuel.ELECTRIC, None, Gearbox.AUTOMATIC)
        assert (car.model, car.region) == ("Model 3", "Рівненська")

    def test_duplicates_and_foreign_links_are_skipped(self) -> None:
        promo = autoria_card(7)
        other = {"link": "https://auto.ria.com/uk/news/1.html", "price": {}}
        cars = AutoRiaSource().parse(autoria_page([promo, promo, other]), RATES)
        assert [car.external_id for car in cars] == ["7"]

    def test_model_falls_back_to_slug_when_title_differs(self) -> None:
        card = autoria_card(
            8, make="land-rover", model="range-rover-sport", title="Range Rover Sport 2019"
        )
        [car] = AutoRiaSource().parse(autoria_page([card]), RATES)
        assert (car.make, car.model) == ("Land Rover", "Range Rover Sport")

    def test_broken_page_raises(self) -> None:
        with pytest.raises(ParseError):
            AutoRiaSource().parse("<html>captcha</html>", RATES)
        with pytest.raises(ParseError):
            AutoRiaSource().parse('window.__PINIA__ = {"x": 1};', RATES)

    def test_page_url_sorts_newest_first(self) -> None:
        url = AutoRiaSource().page_url(2)
        assert "page=2" in url and "dates.created.desc" in url


class TestOlx:
    def test_parses_ad_and_drops_personal_data(self) -> None:
        [car] = OlxSource().parse(olx_page([olx_ad(942267861)]), RATES)
        assert car.key == "olx:942267861"
        assert (car.make, car.model, car.model_slug, car.year) == (
            "BMW",
            "5 Series",
            "5series",
            2015,
        )
        assert (car.price_usd, car.price_uah, car.mileage_km) == (14500, 580_000, 180_000)
        assert (car.fuel, car.gearbox, car.body, car.engine_l) == (
            Fuel.DIESEL,
            Gearbox.AUTOMATIC,
            Body.WAGON,
            2.0,
        )
        assert (car.city, car.region) == ("Гайсин", "Вінницька")
        assert car.photo_url == "https://img.example/942267861/image;s=480x360"
        assert car.posted_at is not None and car.posted_at.year == 2026
        assert "+380" not in repr(car) and "AA0000AA" not in repr(car)

    def test_uah_price_is_converted_to_usd(self) -> None:
        [car] = OlxSource().parse(olx_page([olx_ad(1, price=(400_000, "UAH"))]), RATES)
        assert (car.price_usd, car.price_uah) == (10_000, 400_000)

    def test_skips_inactive_unknown_category_and_duplicates(self) -> None:
        ads = [olx_ad(1), olx_ad(1), olx_ad(2, status="removed_by_user"), olx_ad(3, category_id=5)]
        cars = OlxSource().parse(olx_page(ads), RATES)
        assert [car.external_id for car in cars] == ["1"]

    def test_exchange_ad_without_price(self) -> None:
        [car] = OlxSource().parse(olx_page([olx_ad(1, price=None)]), RATES)
        assert car.price_usd is None

    def test_e_series_alias(self) -> None:
        ad = olx_ad(1, category_id=1023, model=("E серия", "e-series"))
        [car] = OlxSource().parse(olx_page([ad]), RATES)
        assert (car.make, car.model, car.model_slug) == ("Hyundai", "E Series", "eclass")

    def test_page_url_bounds(self) -> None:
        source = OlxSource()
        assert "page" not in source.page_url(0)
        assert source.page_url(1).endswith("page=2")
        with pytest.raises(ValueError, match="OLX pages"):
            source.page_url(25)

    def test_broken_state_raises(self) -> None:
        with pytest.raises(ParseError):
            OlxSource().parse("<html></html>", RATES)
        with pytest.raises(ParseError):
            OlxSource().parse('window.__PRERENDERED_STATE__= "{\\"x\\":1}";', RATES)
        with pytest.raises(ParseError):
            OlxSource().parse('window.__PRERENDERED_STATE__= "{not json";', RATES)
