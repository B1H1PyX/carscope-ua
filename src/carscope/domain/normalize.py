"""Pure helpers that turn source-specific strings into comparable values.

Both marketplaces describe the same car differently ("Автомат" vs "Автоматична",
"49 тис. км" vs mileage in thousands). Everything that compares, filters or
aggregates listings works on the normalised values produced here.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from carscope.domain.listing import Body, Fuel, Gearbox

__all__ = ["Body", "Fuel", "Gearbox"]

_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")

# Oblast centres and other large cities, so AUTO.RIA listings (city only) can be
# grouped by region like OLX listings (which carry the region themselves).
CITY_REGION: dict[str, str] = {
    "київ": "Київська",
    "вінниця": "Вінницька",
    "луцьк": "Волинська",
    "дніпро": "Дніпропетровська",
    "кривий ріг": "Дніпропетровська",
    "кам'янське": "Дніпропетровська",
    "павлоград": "Дніпропетровська",
    "краматорськ": "Донецька",
    "слов'янськ": "Донецька",
    "житомир": "Житомирська",
    "бердичів": "Житомирська",
    "ужгород": "Закарпатська",
    "мукачево": "Закарпатська",
    "запоріжжя": "Запорізька",
    "івано-франківськ": "Івано-Франківська",
    "калуш": "Івано-Франківська",
    "біла церква": "Київська",
    "бровари": "Київська",
    "бориспіль": "Київська",
    "ірпінь": "Київська",
    "буча": "Київська",
    "кропивницький": "Кіровоградська",
    "олександрія": "Кіровоградська",
    "львів": "Львівська",
    "дрогобич": "Львівська",
    "миколаїв": "Миколаївська",
    "одеса": "Одеська",
    "ізмаїл": "Одеська",
    "полтава": "Полтавська",
    "кременчук": "Полтавська",
    "рівне": "Рівненська",
    "суми": "Сумська",
    "конотоп": "Сумська",
    "тернопіль": "Тернопільська",
    "харків": "Харківська",
    "херсон": "Херсонська",
    "хмельницький": "Хмельницька",
    "кам'янець-подільський": "Хмельницька",
    "черкаси": "Черкаська",
    "умань": "Черкаська",
    "сміла": "Черкаська",
    "чернівці": "Чернівецька",
    "чернігів": "Чернігівська",
    "ніжин": "Чернігівська",
}

_FUEL_WORDS: tuple[tuple[str, Fuel], ...] = (
    ("електро", Fuel.ELECTRIC),
    ("гібрид", Fuel.HYBRID),
    ("hybrid", Fuel.HYBRID),
    ("газ", Fuel.GAS_PETROL),
    ("пропан", Fuel.GAS_PETROL),
    ("метан", Fuel.GAS_PETROL),
    ("дизель", Fuel.DIESEL),
    ("diesel", Fuel.DIESEL),
    ("бензин", Fuel.PETROL),
    ("petrol", Fuel.PETROL),
)

_BODY_WORDS: tuple[tuple[str, Body], ...] = (
    ("позашлях", Body.SUV),
    ("кросовер", Body.SUV),
    ("suv", Body.SUV),
    ("седан", Body.SEDAN),
    ("sedan", Body.SEDAN),
    ("хетчбек", Body.HATCHBACK),
    ("хечбек", Body.HATCHBACK),
    ("hatchback", Body.HATCHBACK),
    ("ліфтбек", Body.HATCHBACK),
    ("універсал", Body.WAGON),
    ("унiверсал", Body.WAGON),  # OLX spells it with a Latin "i"
    ("estate", Body.WAGON),
    ("мінівен", Body.MINIVAN),
    ("мiнiвен", Body.MINIVAN),
    ("minivan", Body.MINIVAN),
    ("мікроавтобус", Body.VAN),
    ("фургон", Body.VAN),
    ("купе", Body.COUPE),
    ("coupe", Body.COUPE),
    ("кабріолет", Body.CONVERTIBLE),
    ("родстер", Body.CONVERTIBLE),
    ("пікап", Body.PICKUP),
    ("pickup", Body.PICKUP),
)


def slugify(text: str) -> str:
    """ "Mercedes-Benz" -> "mercedes-benz", "5 Series" -> "5-series" (sources share these)."""
    return re.sub(r"[^0-9a-zа-яіїєґ]+", "-", text.lower()).strip("-")


def model_key(text: str) -> str:
    """Grouping key that ignores separators: "RAV 4", "RAV4" and "rav-4" are one model."""
    return re.sub(r"[^0-9a-zа-яіїєґ]+", "", text.lower())


def first_number(text: str | None) -> float | None:
    """Return the first number in ``text`` ("2,5 л" -> 2.5), or None."""
    if not text:
        return None
    match = _NUMBER_RE.search(text.replace(" ", " "))
    if match is None:
        return None
    return float(match.group(0).replace(",", "."))


def parse_mileage_km(text: str | None) -> int | None:
    """ "49 тис. км" -> 49000, "без пробігу" -> 0, "120000 км" -> 120000."""
    if not text:
        return None
    lowered = text.lower()
    if "без пробігу" in lowered or "новий" in lowered:
        return 0
    value = first_number(lowered.replace(" ", ""))
    if value is None:
        return None
    if "тис" in lowered:
        value *= 1000
    return round(value)


def parse_fuel(text: str | None) -> Fuel | None:
    if not text:
        return None
    lowered = text.lower()
    for word, fuel in _FUEL_WORDS:
        if word in lowered:
            return fuel
    return Fuel.OTHER


def parse_gearbox(text: str | None) -> Gearbox | None:
    """Robot, CVT and tiptronic count as automatic, as buyers search them that way."""
    if not text:
        return None
    lowered = text.lower()
    if "механ" in lowered or "manual" in lowered:
        return Gearbox.MANUAL
    automatic_words = ("автомат", "робот", "варіатор", "типтронік", "адаптив", "automatic")
    if any(word in lowered for word in automatic_words):
        return Gearbox.AUTOMATIC
    return None


def parse_body(text: str | None) -> Body | None:
    if not text:
        return None
    lowered = text.lower()
    for word, body in _BODY_WORDS:
        if word in lowered:
            return body
    return None


REGIONS: tuple[str, ...] = (
    "Вінницька",
    "Волинська",
    "Дніпропетровська",
    "Донецька",
    "Житомирська",
    "Закарпатська",
    "Запорізька",
    "Івано-Франківська",
    "Київська",
    "Кіровоградська",
    "Луганська",
    "Львівська",
    "Миколаївська",
    "Одеська",
    "Полтавська",
    "Рівненська",
    "Сумська",
    "Тернопільська",
    "Харківська",
    "Херсонська",
    "Хмельницька",
    "Черкаська",
    "Чернівецька",
    "Чернігівська",
)


def clean_region(name: str | None) -> str | None:
    """Map any spelling to an oblast name: "Вінницька область", "Дніпропетровськ" ->
    "Вінницька", "Дніпропетровська". Kyiv city counts as Kyiv oblast."""
    if not name:
        return None
    text = name.replace("область", "").replace("обл.", "").strip().lower()
    if text in {"київ", "м. київ"}:
        return "Київська"
    stem = text[:7]
    for region in REGIONS:
        if region.lower().startswith(stem):
            return region
    return None


def split_city(raw: str | None) -> tuple[str | None, str | None]:
    """AUTO.RIA writes "Рівне (Рівненська)" when a city name is ambiguous."""
    if not raw:
        return None, None
    match = re.match(r"^\s*(.+?)\s*\((.+?)\)\s*$", raw)
    if match:
        return match.group(1), clean_region(match.group(2))
    city = raw.strip()
    return city, CITY_REGION.get(city.lower())


def canonical_make(raw: str) -> str:
    """Make names as people write them: "bmw" -> "BMW", "land-rover" -> "Land Rover"."""
    text = raw.replace("-", " ").replace("_", " ").strip()
    if not text:
        return "Unknown"
    special = {
        "bmw": "BMW",
        "vaz": "ВАЗ",
        "ваз": "ВАЗ",
        "gaz": "ГАЗ",
        "zaz": "ЗАЗ",
        "mg": "MG",
        "byd": "BYD",
        "gmc": "GMC",
        "ds": "DS",
        "kia": "Kia",
        "mini": "MINI",
        "seat": "SEAT",
        "uaz": "УАЗ",
        "ram": "RAM",
        "jac": "JAC",
        "dacia": "Dacia",
        "geely": "Geely",
    }
    lowered = text.lower()
    if lowered in special:
        return special[lowered]
    if lowered.replace(" ", "") == "mercedesbenz":
        return "Mercedes-Benz"
    return " ".join(part.capitalize() for part in text.split())


def canonical_model(raw: str) -> str:
    """Keep the source's spelling ("CX-5", "5 Series"); only fix all-lowercase slugs."""
    text = raw.replace("_", " ").strip()
    if not text:
        return "Unknown"
    if not text.islower():
        return text
    parts = text.replace("-", " ").split() if not any(c.isdigit() for c in text) else [text]
    return " ".join(
        part.upper() if any(c.isdigit() for c in part) else part.title() for part in parts
    )


def to_usd(amount: float | None, currency: str, rates_to_uah: Mapping[str, float]) -> int | None:
    """Convert a price to USD through UAH using the official rates of the day."""
    if amount is None or amount <= 0:
        return None
    code = currency.upper()
    if code == "USD":
        return round(amount)
    if code not in {"UAH", "EUR"} or "USD" not in rates_to_uah:
        return None
    uah = amount if code == "UAH" else amount * rates_to_uah.get("EUR", 0.0)
    if uah <= 0:
        return None
    return round(uah / rates_to_uah["USD"])


def to_uah(amount: float | None, currency: str, rates_to_uah: Mapping[str, float]) -> int | None:
    if amount is None or amount <= 0:
        return None
    code = currency.upper()
    if code == "UAH":
        return round(amount)
    rate = rates_to_uah.get(code)
    return round(amount * rate) if rate else None
