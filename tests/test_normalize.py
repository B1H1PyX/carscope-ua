from __future__ import annotations

import pytest

from carscope.domain import normalize as norm
from carscope.domain.listing import Body, Fuel, Gearbox

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("text", "km"),
    [("49 тис. км", 49_000), ("1,5 тис. км", 1_500), ("120000 км", 120_000), ("без пробігу", 0),
     (None, None), ("не вказано", None)],
)  # fmt: skip
def test_parse_mileage(text: str | None, km: int | None) -> None:
    assert norm.parse_mileage_km(text) == km


@pytest.mark.parametrize(
    ("text", "fuel"),
    [("Бензин", Fuel.PETROL), ("Газ / бензин", Fuel.GAS_PETROL), ("Гібрид (MHEV)", Fuel.HYBRID),
     ("Електро", Fuel.ELECTRIC), ("Дизель", Fuel.DIESEL), ("Водень", Fuel.OTHER), ("", None)],
)  # fmt: skip
def test_parse_fuel(text: str, fuel: Fuel | None) -> None:
    assert norm.parse_fuel(text) == fuel


@pytest.mark.parametrize(
    ("text", "gearbox"),
    [("Механічна", Gearbox.MANUAL), ("Автомат", Gearbox.AUTOMATIC), ("Робот", Gearbox.AUTOMATIC),
     ("Варіатор", Gearbox.AUTOMATIC), ("Адаптивна", Gearbox.AUTOMATIC), ("629 км", None)],
)  # fmt: skip
def test_parse_gearbox(text: str, gearbox: Gearbox | None) -> None:
    assert norm.parse_gearbox(text) == gearbox


@pytest.mark.parametrize(
    ("text", "body"),
    [("Позашляховик / Кроссовер", Body.SUV), ("Унiверсал", Body.WAGON), ("Седан BMW", Body.SEDAN),
     ("Мінівен", Body.MINIVAN), ("Легковий фургон (до 1,5 т)", Body.VAN), ("Лімузин", None)],
)  # fmt: skip
def test_parse_body(text: str, body: Body | None) -> None:
    assert norm.parse_body(text) == body


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("Рівне (Рівненська)", ("Рівне", "Рівненська")), ("Дніпро (Дніпропетровськ)", ("Дніпро", "Дніпропетровська")),
     ("Київ", ("Київ", "Київська")), ("Охтирка", ("Охтирка", None)), (None, (None, None))],
)  # fmt: skip
def test_split_city(raw: str | None, expected: tuple[str | None, str | None]) -> None:
    assert norm.split_city(raw) == expected


def test_clean_region_variants() -> None:
    assert norm.clean_region("Вінницька область") == "Вінницька"
    assert norm.clean_region("Київ") == "Київська"
    assert norm.clean_region("Марс") is None


@pytest.mark.parametrize(
    ("raw", "make"),
    [("bmw", "BMW"), ("land-rover", "Land Rover"), ("mercedes-benz", "Mercedes-Benz"),
     ("Mercedes Benz", "Mercedes-Benz"), ("vaz", "ВАЗ"), ("ВАЗ", "ВАЗ"), ("", "Unknown")],
)  # fmt: skip
def test_canonical_make(raw: str, make: str) -> None:
    assert norm.canonical_make(raw) == make


def test_canonical_model_keeps_source_spelling() -> None:
    assert norm.canonical_model("CX-5") == "CX-5"
    assert norm.canonical_model("cx-5") == "CX-5"
    assert norm.canonical_model("range-rover") == "Range Rover"
    assert norm.canonical_model("") == "Unknown"


def test_model_key_ignores_separators() -> None:
    assert norm.model_key("RAV 4") == norm.model_key("rav4") == norm.model_key("Rav-4") == "rav4"


def test_slugify() -> None:
    assert norm.slugify("Mercedes-Benz") == "mercedes-benz"
    assert norm.slugify(" 5 Series ") == "5-series"


def test_currency_conversion() -> None:
    rates = {"USD": 40.0, "EUR": 44.0}
    assert norm.to_usd(400_000, "UAH", rates) == 10_000
    assert norm.to_usd(10_000, "EUR", rates) == 11_000
    assert norm.to_usd(9_999, "usd", rates) == 9_999
    assert norm.to_usd(0, "USD", rates) is None
    assert norm.to_usd(100, "PLN", rates) is None
    assert norm.to_uah(10, "USD", rates) == 400
    assert norm.to_uah(10, "UAH", rates) == 10
    assert norm.to_uah(10, "PLN", rates) is None


def test_first_number() -> None:
    assert norm.first_number("2,5 л") == 2.5
    assert norm.first_number("немає") is None
