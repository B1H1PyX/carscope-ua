"""HTTP access that behaves like a considerate crawler.

* Every URL is checked against the site's robots.txt before it is fetched.
* Requests to one host are spaced out (``min_delay`` seconds, plus jitter).
* The client says who it is in the User-Agent instead of pretending to be a browser.
* 429 / 5xx answers are retried with exponential back-off; nothing else is.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from collections.abc import Awaitable, Callable
from types import TracebackType
from urllib.parse import urlsplit

import httpx

from carscope.sources.robots import RobotsPolicy

logger = logging.getLogger(__name__)

USER_AGENT = "CarScopeUA/0.1 (+https://github.com/B1H1PyX/carscope-ua; market analytics)"


class FetchError(RuntimeError):
    """A page could not be fetched (blocked by robots.txt, HTTP error, or timeout)."""


class PoliteClient:
    def __init__(
        self,
        *,
        min_delay: float = 3.0,
        jitter: float = 1.5,
        max_retries: int = 3,
        timeout: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._min_delay = min_delay
        self._jitter = jitter
        self._max_retries = max_retries
        self._sleep = sleep
        self._robots: dict[str, RobotsPolicy] = {}
        self._last_hit: dict[str, float] = {}
        self._client = httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            transport=transport,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "uk-UA,uk;q=0.9",
            },
        )

    async def __aenter__(self) -> PoliteClient:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self._client.aclose()

    async def get_text(self, url: str) -> str:
        if not await self.allowed(url):
            raise FetchError(f"robots.txt disallows {url}")
        host = urlsplit(url).netloc
        for attempt in range(self._max_retries + 1):
            await self._wait_turn(host)
            try:
                response = await self._client.get(url)
            except httpx.TransportError as exc:
                if attempt == self._max_retries:
                    raise FetchError(f"{url}: {exc}") from exc
                await self._backoff(attempt)
                continue
            if response.status_code == 429 or response.status_code >= 500:
                if attempt == self._max_retries:
                    raise FetchError(f"{url}: HTTP {response.status_code}")
                await self._backoff(attempt, response.headers.get("Retry-After"))
                continue
            if response.status_code != 200:
                raise FetchError(f"{url}: HTTP {response.status_code}")
            return response.text
        raise FetchError(f"{url}: retries exhausted")  # pragma: no cover - loop always returns

    async def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        policy = self._robots.get(origin)
        if policy is None:
            policy = await self._load_robots(origin)
            self._robots[origin] = policy
        return policy.can_fetch(url)

    async def _load_robots(self, origin: str) -> RobotsPolicy:
        try:
            response = await self._client.get(f"{origin}/robots.txt")
        except httpx.HTTPError:
            # No answer at all: stay on the safe side and fetch nothing from that host.
            logger.warning("robots.txt unreachable for %s, skipping host", origin)
            return RobotsPolicy.deny_all()
        if response.status_code >= 500:
            return RobotsPolicy.deny_all()
        if response.status_code >= 400:
            return RobotsPolicy.allow_all()
        return RobotsPolicy.parse(response.text, USER_AGENT)

    async def _wait_turn(self, host: str) -> None:
        last = self._last_hit.get(host)
        if last is not None:
            # Jitter avoids a fixed request rhythm; it is not security-sensitive.
            jitter = random.uniform(0, self._jitter)  # noqa: S311  # nosec B311
            gap = self._min_delay + jitter - (time.monotonic() - last)
            if gap > 0:
                await self._sleep(gap)
        self._last_hit[host] = time.monotonic()

    async def _backoff(self, attempt: int, retry_after: str | None = None) -> None:
        delay = 2 ** (attempt + 2)
        if retry_after and retry_after.isdigit():
            delay = max(delay, min(int(retry_after), 300))
        logger.info("backing off %ss", delay)
        await self._sleep(delay)
