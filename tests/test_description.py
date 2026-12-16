from __future__ import annotations

from datetime import timedelta

import pytest

from carscope.domain.description import (
    Specs,
    pack_codes,
    parse_age,
    parse_specs,
    unpack_codes,
    word_codes,
)


def test_codes_ignore_order_markup_case_and_word_endings() -> None:
    first = word_codes("Гарний стан,<br />літня гума &amp; масло")
    assert first == word_codes("МАСЛО: гума, стан гарний, літня")
    assert word_codes("двигуна") == word_codes("Двигуном")


def test_codes_keep_no_numbers() -> None:
    assert word_codes("Телефон 067 123 45 67") == word_codes("телефон")


def test_negation_changes_the_word() -> None:
    assert word_codes("не битий") != word_codes("битий")
    assert word_codes("не битий") == word_codes("НЕ битий")


# The same pairs are checked in carworth-ua, where the browser computes the codes.
@pytest.mark.parametrize(
    ("text", "codes"),
    [("", ()), (None, ()), ("стан", (10610,)), ("не битий, стан", (10610, 14793))],
)
def test_known_codes(text: str | None, codes: tuple[int, ...]) -> None:
    assert word_codes(text) == codes


def test_codes_survive_storage() -> None:
    codes = word_codes("повний привід, шкіряний салон, люк")
    assert unpack_codes(pack_codes(codes)) == codes


@pytest.mark.parametrize(
    ("subtitle", "specs"),
    [
        (None, Specs()),
        ("B8", Specs("B8")),
        ("F30 (FL)  •  328i AT (245 к.с.)  •  M-Sport", Specs("F30 (FL)", 245, "M-Sport")),
        ("1.9dCi MT (116 к.с)", Specs(None, 116)),
    ],
)
def test_parse_specs(subtitle: str | None, specs: Specs) -> None:
    assert parse_specs(subtitle) == specs


@pytest.mark.parametrize(
    ("text", "age"),
    [
        ("22 дні тому", timedelta(days=22)),
        ("5 днів тому", timedelta(days=5)),
        ("1 день тому", timedelta(days=1)),
        ("3 години тому", timedelta(hours=3)),
        ("10 хвилин тому", timedelta(minutes=10)),
        ("Місяць тому", None),
        (None, None),
    ],
)
def test_parse_age(text: str | None, age: timedelta | None) -> None:
    assert parse_age(text) == age
