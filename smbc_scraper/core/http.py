# smbc_scraper/core/http.py

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional, Protocol

import httpx2
from hishel import AsyncSqliteStorage
from hishel.httpx2 import AsyncCacheTransport
from loguru import logger
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)


class RateLimiter:
    """A simple async rate limiter to ensure we don't hit servers too fast."""

    def __init__(self, rate: float = 10.0):
        self.period = 1.0 / rate
        self.last_request_time = 0.0
        self._lock = asyncio.Lock()

    async def wait(self):
        async with self._lock:
            now = asyncio.get_event_loop().time()
            elapsed = now - self.last_request_time
            if elapsed < self.period:
                await asyncio.sleep(self.period - elapsed)
            self.last_request_time = asyncio.get_event_loop().time()


class HttpGetClient(Protocol):
    """Protocol for collaborators that provide the GET surface used by scrapers."""

    async def get(self, url: str) -> Optional[httpx2.Response]: ...


class FetchClient(Protocol):
    """Protocol for collaborators that need uncached requests."""

    async def fetch(
        self, url: str, *, allow_server_error: bool = False
    ) -> Optional[httpx2.Response]: ...


class HttpClient:
    """HTTP wrapper with caching, retries, and rate limiting."""

    def __init__(
        self,
        cache_dir: str | Path,
        rate_limit: float = 10.0,
        user_agent: str = "SMBC-Scraper/1.0",
    ):
        self.rate_limiter = RateLimiter(rate_limit)

        # Define retry strategy
        self.retryer = AsyncRetrying(
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1, min=2, max=10),
            retry=retry_if_exception_type(
                (httpx2.TimeoutException, httpx2.ConnectError, httpx2.HTTPStatusError)
            ),
            reraise=True,
        )

        # Set up caching transport
        transport = AsyncCacheTransport(
            next_transport=httpx2.AsyncHTTPTransport(
                retries=0
            ),  # Retries handled by tenacity
            storage=AsyncSqliteStorage(database_path=Path(cache_dir) / "http_cache.db"),
        )

        self.client = httpx2.AsyncClient(
            transport=transport,
            headers={"User-Agent": user_agent},
        )
        self.uncached = httpx2.AsyncClient(
            headers={"User-Agent": user_agent}, timeout=60.0, follow_redirects=True
        )
        logger.info(
            "HttpClient initialized. "
            f"Rate limit: {rate_limit} req/s. Cache: {cache_dir}"
        )

    async def get(self, url: str) -> Optional[httpx2.Response]:
        """Performs a cached, rate-limited, retrying GET request."""
        return await self._request(self.client, url, allow_server_error=False)

    async def fetch(
        self, url: str, *, allow_server_error: bool = False
    ) -> Optional[httpx2.Response]:
        """Like get, but always goes to the network.

        For pages that change, and for files the caller stores itself.
        """
        return await self._request(
            self.uncached, url, allow_server_error=allow_server_error
        )

    async def _request(
        self, client: httpx2.AsyncClient, url: str, *, allow_server_error: bool
    ) -> Optional[httpx2.Response]:
        await self.rate_limiter.wait()

        try:
            # copy() because one AsyncRetrying keeps per-call state.
            async for attempt in self.retryer.copy():
                with attempt:
                    logger.debug(
                        f"GET {url} (Attempt {attempt.retry_state.attempt_number})"
                    )
                    response = await client.get(url)

                    # Raise for 403 (Forbidden), 429 (Too Many Requests),
                    # and 5xx errors to trigger retry
                    if response.status_code in {403, 429} or (
                        response.status_code >= 500 and not allow_server_error
                    ):
                        response.raise_for_status()

                    return response
        except httpx2.HTTPError as e:
            logger.error(f"Failed to fetch {url}: {e}")
            return None

        return None  # Should be unreachable

    async def close(self):
        """Closes the underlying httpx2 clients."""
        await self.client.aclose()
        await self.uncached.aclose()
        logger.info("HttpClient closed.")
