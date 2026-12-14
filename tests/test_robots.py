from __future__ import annotations

import pytest

from carscope.sources.robots import RobotsPolicy

pytestmark = pytest.mark.unit

AGENT = "CarScopeUA/0.1"

ROBOTS = """
User-agent: Mediapartners-Google
Disallow:

User-agent: CriteoBot/0.1
Disallow: /

User-agent: *
Disallow: */api/*
Disallow: */search/
Disallow: /private$
Allow: /api/public/
"""


def test_wildcards_and_longest_match() -> None:
    policy = RobotsPolicy.parse(ROBOTS, AGENT)
    assert policy.can_fetch("https://x.ua/uk/search/?a=1") is False
    assert policy.can_fetch("https://x.ua/uk/transport/cars/?search%5Border%5D=1") is True
    assert policy.can_fetch("https://x.ua/v1/api/offers") is False
    assert policy.can_fetch("https://x.ua/private") is False
    assert policy.can_fetch("https://x.ua/private/page") is True
    # "Allow: /api/public/" is longer than "*/api/*", so it wins.
    assert policy.can_fetch("https://x.ua/api/public/list") is True


def test_empty_disallow_closes_its_group() -> None:
    """Google's empty Disallow must not merge with the CriteoBot block below it."""
    google = RobotsPolicy.parse(ROBOTS, "Mediapartners-Google")
    assert google.can_fetch("https://x.ua/anything") is True
    criteo = RobotsPolicy.parse(ROBOTS, "CriteoBot/0.1")
    assert criteo.can_fetch("https://x.ua/anything") is False


def test_specific_group_beats_star() -> None:
    text = "User-agent: *\nDisallow: /\n\nUser-agent: carscopeua\nAllow: /cars\nDisallow: /\n"
    policy = RobotsPolicy.parse(text, AGENT)
    assert policy.can_fetch("https://x.ua/cars/1") is True
    assert policy.can_fetch("https://x.ua/other") is False


def test_defaults() -> None:
    assert RobotsPolicy.allow_all().can_fetch("https://x.ua/a") is True
    assert RobotsPolicy.deny_all().can_fetch("https://x.ua/a") is False
    assert RobotsPolicy.parse("# nothing", AGENT).can_fetch("https://x.ua/a") is True
