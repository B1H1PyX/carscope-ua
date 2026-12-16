"""What an ad says about a car beyond the form fields, without keeping the ad's text.

Sellers write names, phone numbers and plates into descriptions, and the database is public.
So a description is reduced to a set of word codes: numbers are dropped, every word is cut to
its stem and hashed into one of 65 536 codes, and the order is lost. That is enough to learn
that "rust" or "new timing belt" moves the price, but not to restore the text.
"""

from __future__ import annotations

import html
import re
import struct
import zlib
from datetime import timedelta
from typing import NamedTuple

STEM_LENGTH = 6
MAX_CODES = 300
_TAG = re.compile(r"<[^>]+>")
_WORD = re.compile(r"[a-zа-яіїєґё]+")
_APOSTROPHE = re.compile(r"['’ʼ`]")
_NEGATIONS = frozenset({"не", "ни", "ні", "без", "нет"})


def word_codes(text: str | None) -> tuple[int, ...]:
    """Sorted distinct codes of the words in a description (Ukrainian, Russian or English)."""
    if not text:
        return ()
    plain = _APOSTROPHE.sub("", _TAG.sub(" ", html.unescape(text)).lower())
    codes: set[int] = set()
    negated = False
    for word in _WORD.findall(plain):
        if word in _NEGATIONS:
            # "not painted" must not look like "painted": the negation joins the next word.
            negated = True
            continue
        if len(word) > 2:
            stem = ("!" if negated else "") + word[:STEM_LENGTH]
            codes.add(zlib.crc32(stem.encode()) & 0xFFFF)
        negated = False
    return tuple(sorted(codes)[:MAX_CODES])


def pack_codes(codes: tuple[int, ...]) -> bytes:
    return struct.pack(f"<{len(codes)}H", *codes)


def unpack_codes(data: bytes) -> tuple[int, ...]:
    return struct.unpack(f"<{len(data) // 2}H", data)


class Specs(NamedTuple):
    generation: str | None = None
    power_hp: int | None = None
    trim: str | None = None


_POWER = re.compile(r"\((\d{2,4})\s*к\.\s?с")


def parse_specs(subtitle: str | None) -> Specs:
    """AUTO.RIA subtitle: "F30 (FL)  •  328i AT (245 к.с.)  •  M-Sport"."""
    if not subtitle:
        return Specs()
    parts = [part.strip() for part in subtitle.split("•") if part.strip()]
    generation = trim = None
    power = None
    for index, part in enumerate(parts):
        match = _POWER.search(part)
        if match:
            power = int(match.group(1))
        elif index == 0:
            generation = part[:48]
        else:
            trim = part[:48]
    return Specs(generation, power, trim)


_AGE = re.compile(r"(\d+)\s+(хвилин|годин|д(?:ень|н))", re.IGNORECASE)


def parse_age(text: str | None) -> timedelta | None:
    """ "22 дні тому" -> 22 days. "Місяць тому" covers anything older, so it is unknown."""
    match = _AGE.match(text.strip()) if text else None
    if match is None:
        return None
    amount, unit = int(match.group(1)), match.group(2).lower()
    if unit == "хвилин":
        return timedelta(minutes=amount)
    return timedelta(hours=amount) if unit == "годин" else timedelta(days=amount)
