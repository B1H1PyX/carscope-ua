from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import pytest

from carscope.domain.listing import Body, Fuel, Gearbox, Listing, Source
from carscope.sources.autoria import FRESH_PAGES, AutoRiaSource
from carscope.sources.base import Page, ParseError
from carscope.sources.olx import SEED_BANDS, OlxSource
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

    def test_walk_visits_every_page_until_an_empty_one(self) -> None:
        plan = AutoRiaSource().walk()
        assert "page=0" in next(plan)
        assert "page=1" in plan.send(Page([autoria_listing()]))
        assert "page=2" in plan.send(None)  # a failed page does not end the crawl
        with pytest.raises(StopIteration):
            plan.send(Page([]))

    def test_walk_resumes_after_the_newest_pages(self) -> None:
        source = AutoRiaSource()
        plan = source.walk(resume=500)
        urls = [next(plan)] + [plan.send(Page([autoria_listing()])) for _ in range(FRESH_PAGES)]
        assert [_page(url) for url in urls] == [*range(FRESH_PAGES), 500]
        assert source.position == 500
        plan.send(Page([autoria_listing()]))
        assert source.position == 501
        with pytest.raises(StopIteration):
            plan.send(Page([]))
        assert source.position == 0  # finished: the next run starts from the top

    def test_walk_stops_at_the_reported_end(self) -> None:
        """Past the last page AUTO.RIA redirects to page one, which looks like a normal page."""
        source = AutoRiaSource()
        plan = source.walk()
        next(plan)
        assert _page(plan.send(Page([autoria_listing()], total=101))) == 1
        with pytest.raises(StopIteration):
            plan.send(Page([autoria_listing()], total=101))
        assert source.position == 0

    def test_walk_gives_up_a_resume_point_past_the_end(self) -> None:
        source = AutoRiaSource()
        plan = source.walk(resume=9_192)
        next(plan)
        for _ in range(FRESH_PAGES - 1):
            plan.send(Page([autoria_listing()], total=306_076))
        with pytest.raises(StopIteration):
            plan.send(Page([autoria_listing()], total=306_076))
        assert source.position == 0

    def test_page_reports_the_total(self) -> None:
        assert AutoRiaSource().parse_page(autoria_page([], total=306_076), RATES).total == 306_076

    def test_small_resume_starts_from_the_top(self) -> None:
        assert _page(next(AutoRiaSource().walk(resume=10))) == 0


def _price(url: str) -> tuple[str, str]:
    query = parse_qs(urlsplit(url).query)
    return query["search[filter_float_price:from]"][0], query["search[filter_float_price:to]"][0]


def _page(url: str) -> int:
    return int(parse_qs(urlsplit(url).query)["page"][0])


def _car() -> Listing:
    return OlxSource().parse(olx_page([olx_ad(1)]), RATES)[0]


def autoria_listing() -> Listing:
    return AutoRiaSource().parse(autoria_page([autoria_card(1)]), RATES)[0]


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

    def test_recovers_dollar_prices_hidden_by_olx_conversion(self) -> None:
        rate = 40.1234  # OLX's own rate, close to but not equal to the NBU one (40)
        dollars = [2_800, 13_000, 5_500, 7_350, 990, 21_400]
        ads = [
            olx_ad(
                n,
                price=(int(usd * rate), "UAH"),
                display=f"{usd * rate:,.2f} грн.".replace(",", " "),
            )
            for n, usd in enumerate(dollars)
        ]
        ads.append(olx_ad(99, price=(400_000, "UAH"), display="400 000 грн."))
        cars = OlxSource().parse(olx_page(ads), RATES)
        # The last seller typed hryvnias, so that price is converted at the NBU rate.
        assert [car.price_usd for car in cars] == [*dollars, 10_000]

    def test_falls_back_to_nbu_rate_when_too_few_prices_agree(self) -> None:
        ad = olx_ad(1, price=(112_345, "UAH"), display="112 345.67 грн.")
        [car] = OlxSource().parse(olx_page([ad]), RATES)
        assert car.price_usd == round(112_345 / 40)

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

    def test_parse_page_reads_the_result_count(self) -> None:
        page = OlxSource().parse_page(olx_page([olx_ad(1)], total=640), RATES)
        assert (len(page.listings), page.total) == (1, 640)

    def test_walk_splits_capped_price_bands(self) -> None:
        plan = OlxSource().walk()
        first = next(plan)
        assert _price(first) == ("0", "39999") and "page" not in first
        # 1000 or more ads: OLX would cut the list, so the band is halved.
        lower = plan.send(Page([], total=1000))
        assert _price(lower) == ("0", "19999")
        # 120 ads fit in 3 pages of 40.
        assert "page=2" in plan.send(Page([], total=120))
        assert "page=3" in plan.send(Page([_car()]))
        upper = plan.send(Page([_car()]))
        assert _price(upper) == ("20000", "39999")
        # A failed probe skips its band instead of stopping the crawl.
        assert _price(plan.send(None)) == ("40000", "99999")

    def test_walk_covers_every_seed_band_once(self) -> None:
        plan = OlxSource().walk()
        urls = [next(plan)]
        while True:
            try:
                urls.append(plan.send(Page([], total=10)))
            except StopIteration:
                break
        assert len(urls) == len(SEED_BANDS) - 1

    def test_broken_state_raises(self) -> None:
        with pytest.raises(ParseError):
            OlxSource().parse("<html></html>", RATES)
        with pytest.raises(ParseError):
            OlxSource().parse('window.__PRERENDERED_STATE__= "{\\"x\\":1}";', RATES)
        with pytest.raises(ParseError):
            OlxSource().parse('window.__PRERENDERED_STATE__= "{not json";', RATES)
