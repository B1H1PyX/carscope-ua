from __future__ import annotations

import httpx
import pytest
import respx

from carscope.services.rates import FALLBACK_RATES, NBU_URL, fetch_rates
from carscope.sources.http import USER_AGENT, FetchError, PoliteClient

pytestmark = pytest.mark.integration

ROBOTS = "User-agent: *\nDisallow: */api/*\n"


class Sleeps:
    def __init__(self) -> None:
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


@respx.mock
async def test_respects_robots_and_identifies_itself() -> None:
    respx.get("https://site.ua/robots.txt").respond(200, text=ROBOTS)
    page = respx.get("https://site.ua/cars").respond(200, text="ok")
    async with PoliteClient(min_delay=0, jitter=0, sleep=Sleeps()) as client:
        assert await client.get_text("https://site.ua/cars") == "ok"
        with pytest.raises(FetchError, match=r"robots\.txt"):
            await client.get_text("https://site.ua/v1/api/offers")
    assert page.calls.last.request.headers["User-Agent"] == USER_AGENT
    assert respx.calls.call_count == 2  # robots.txt is fetched once and cached


@respx.mock
async def test_spaces_out_requests_to_one_host() -> None:
    respx.get("https://site.ua/robots.txt").respond(404)
    respx.get("https://site.ua/a").respond(200, text="a")
    sleeps = Sleeps()
    async with PoliteClient(min_delay=5, jitter=0, sleep=sleeps) as client:
        await client.get_text("https://site.ua/a")
        await client.get_text("https://site.ua/a")
    assert len(sleeps.calls) == 1 and 4.9 < sleeps.calls[0] <= 5


@respx.mock
async def test_retries_429_and_5xx_then_gives_up() -> None:
    respx.get("https://site.ua/robots.txt").respond(200, text="")
    route = respx.get("https://site.ua/busy")
    route.side_effect = [
        httpx.Response(429, headers={"Retry-After": "30"}),
        httpx.Response(200, text="done"),
    ]
    sleeps = Sleeps()
    async with PoliteClient(min_delay=0, jitter=0, sleep=sleeps) as client:
        assert await client.get_text("https://site.ua/busy") == "done"
        assert 30 in sleeps.calls
        respx.get("https://site.ua/down").respond(503)
        with pytest.raises(FetchError, match="503"):
            await client.get_text("https://site.ua/down")
        respx.get("https://site.ua/gone").respond(404)
        with pytest.raises(FetchError, match="404"):
            await client.get_text("https://site.ua/gone")
        respx.get("https://site.ua/flaky").mock(side_effect=httpx.ConnectError("boom"))
        with pytest.raises(FetchError, match="boom"):
            await client.get_text("https://site.ua/flaky")


@respx.mock
async def test_unreachable_or_broken_robots_blocks_host() -> None:
    respx.get("https://down.ua/robots.txt").mock(side_effect=httpx.ConnectError("no route"))
    respx.get("https://err.ua/robots.txt").respond(500)
    async with PoliteClient(min_delay=0, sleep=Sleeps()) as client:
        assert await client.allowed("https://down.ua/cars") is False
        assert await client.allowed("https://err.ua/cars") is False


@respx.mock
async def test_nbu_rates_and_fallback() -> None:
    respx.get(NBU_URL).respond(
        200,
        json=[{"cc": "USD", "rate": 45.3}, {"cc": "EUR", "rate": 48.8}, {"cc": "PLN", "rate": 11}],
    )
    async with httpx.AsyncClient() as client:
        assert await fetch_rates(client) == {"USD": 45.3, "EUR": 48.8}
        respx.get(NBU_URL).respond(500)
        assert await fetch_rates(client) == FALLBACK_RATES
        respx.get(NBU_URL).respond(200, json=[{"cc": "USD", "rate": 45.3}])
        assert await fetch_rates(client) == FALLBACK_RATES
