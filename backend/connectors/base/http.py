"""Shared HTTP client for connectors.

- One `httpx.AsyncClient` per connector instance, with a timeout on every request.
- Polite pacing: at most one request per `min_interval_seconds` per connector in a process.
- Short in-request retries for transient failures (network, 5xx); the worker's job-level
  retry policy (attempts + backoff) applies on top.
- HTTP status codes and block pages are mapped to connector errors:
  429 -> RateLimited, 5xx/network -> ConnectorUnavailable, timeout -> ConnectorTimeout,
  401 -> SessionRequired, 403 or a detected challenge page -> Blocked.

MP Scanner does not try to get around anti-bot checks: a challenge stops the scan.
"""

import asyncio
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

from connectors.base.exceptions import (
    Blocked,
    ConnectorError,
    ConnectorTimeout,
    ConnectorUnavailable,
    ParseError,
    RateLimited,
    SessionRequired,
)
from core.logging import get_logger

log = get_logger(__name__)

# Returns a reason when the response is a block / challenge page, else None.
BlockDetector = Callable[[httpx.Response, str], str | None]

_pacing_locks: dict[tuple[int, str], asyncio.Lock] = {}
_last_request: dict[str, float] = {}


async def _pace(key: str, min_interval: float) -> None:
    if min_interval <= 0:
        return
    loop_key = (id(asyncio.get_running_loop()), key)
    lock = _pacing_locks.setdefault(loop_key, asyncio.Lock())
    async with lock:
        wait = _last_request.get(key, 0.0) + min_interval - time.monotonic()
        if wait > 0:
            await asyncio.sleep(wait)
        _last_request[key] = time.monotonic()


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After")
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        return None


# Interstitial pages that replace the requested content (any status).
_CHALLENGE_MARKERS = (
    "cf-chl-",
    "/cdn-cgi/challenge-platform",
    "attention required! | cloudflare",
    "<title>just a moment...</title>",
    "captcha-delivery.com",
)
# CAPTCHA widgets: only treated as a block on error statuses (login forms use them too).
_CAPTCHA_MARKERS = ("g-recaptcha", "h-captcha", "hcaptcha.com", "recaptcha/api")


def challenge_page(response: httpx.Response, text: str) -> str | None:
    """Common anti-bot interstitials (Cloudflare, DataDome, reCAPTCHA/hCaptcha on 4xx/5xx)."""
    head = text[:20000].lower()
    for marker in _CHALLENGE_MARKERS:
        if marker in head:
            return f"challenge page ({marker.strip('<>/.')})"
    if response.status_code in (403, 429, 503):
        for marker in _CAPTCHA_MARKERS:
            if marker in head:
                return f"captcha ({marker})"
    return None


@dataclass
class FetchResult:
    status: int
    url: str
    text: str
    headers: httpx.Headers

    def json(self) -> Any:
        try:
            return json.loads(self.text)
        except json.JSONDecodeError as exc:
            raise ParseError(f"Expected JSON from {self.url}: {exc}") from exc


class HttpFetcher:
    def __init__(
        self,
        connector_id: str,
        *,
        user_agent: str,
        timeout_seconds: float = 20.0,
        min_interval_seconds: float = 2.0,
        retries: int = 1,
        retry_backoff_seconds: float = 1.0,
        max_bytes: int = 8_000_000,
        headers: dict[str, str] | None = None,
        cookies: dict[str, str] | None = None,
        block_detector: BlockDetector | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.connector_id = connector_id
        self.min_interval_seconds = min_interval_seconds
        self.retries = max(0, retries)
        self.retry_backoff_seconds = retry_backoff_seconds
        self.max_bytes = max_bytes
        self.block_detector = block_detector
        self.requests_made = 0
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            follow_redirects=True,
            headers={
                "User-Agent": user_agent,
                "Accept-Language": "en-MY,en;q=0.9,ms;q=0.8",
                **(headers or {}),
            },
            cookies=cookies,
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> FetchResult:
        return await self.request("GET", url, params=params, headers=headers)

    async def get_json(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        merged = {"Accept": "application/json, text/plain, */*", **(headers or {})}
        return (await self.get(url, params=params, headers=merged)).json()

    async def request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        json_body: Any = None,
    ) -> FetchResult:
        clean = {k: v for k, v in (params or {}).items() if v is not None and v != ""}
        attempt = 0
        while True:
            try:
                return await self._once(method, url, clean, headers, json_body)
            except (ConnectorUnavailable, ConnectorTimeout) as exc:
                if attempt >= self.retries:
                    raise
                delay = self.retry_backoff_seconds * (2**attempt)
                attempt += 1
                log.info(
                    "connector_http_retry",
                    connector_id=self.connector_id,
                    url=url,
                    attempt=attempt,
                    error=str(exc),
                )
                await asyncio.sleep(delay)

    async def _once(
        self,
        method: str,
        url: str,
        params: dict[str, Any],
        headers: dict[str, str] | None,
        json_body: Any,
    ) -> FetchResult:
        await _pace(self.connector_id, self.min_interval_seconds)
        self.requests_made += 1
        try:
            response = await self._client.request(
                method, url, params=params, headers=headers, json=json_body
            )
        except httpx.TimeoutException as exc:
            raise ConnectorTimeout(f"Timeout requesting {url}") from exc
        except httpx.TransportError as exc:
            raise ConnectorUnavailable(f"Network error requesting {url}: {exc}") from exc
        if len(response.content) > self.max_bytes:
            raise ParseError(f"Response from {url} exceeds {self.max_bytes} bytes")
        text = response.text
        final_url = str(response.url)
        details: dict[str, object] = {"url": final_url, "status": response.status_code}
        if self.block_detector is not None:
            reason = self.block_detector(response, text)
            if reason:
                raise Blocked(f"Access blocked by marketplace: {reason}", details=details)
        status = response.status_code
        if status == 429:
            raise RateLimited(
                f"Rate limited by {url}",
                retry_after_seconds=_retry_after(response),
                details=details,
            )
        if status == 401:
            raise SessionRequired(f"Login required for {url}", details=details)
        if status == 403:
            raise Blocked(f"Access denied (403) for {url}", details=details)
        if status >= 500:
            raise ConnectorUnavailable(f"Server error {status} for {url}", details=details)
        if status >= 400:
            raise ConnectorError(f"Unexpected status {status} for {url}", details=details)
        return FetchResult(status=status, url=final_url, text=text, headers=response.headers)
