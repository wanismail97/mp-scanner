"""Playwright helpers for `browser` connectors (run only by the browser worker).

Playwright is an optional dependency (`uv sync --extra browser`); the HTTP worker image does
not include it. A connector launches one headless Chromium for the duration of a job.
"""

import asyncio
import json
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from connectors.base.exceptions import ConfigurationError, ConnectorUnavailable
from core.config import get_settings
from core.logging import get_logger

if TYPE_CHECKING:
    from playwright.async_api import Browser, BrowserContext, Playwright, Response

log = get_logger(__name__)

_SAME_SITE = {"lax": "Lax", "strict": "Strict", "none": "None", "no_restriction": "None"}


def playwright_cookies(cookies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Stored cookies (see connectors/sessions.py) -> Playwright `add_cookies` format."""
    out: list[dict[str, Any]] = []
    for c in cookies:
        item: dict[str, Any] = {
            "name": c["name"],
            "value": c["value"],
            "domain": c["domain"],
            "path": c.get("path") or "/",
            "httpOnly": bool(c.get("http_only", False)),
            "secure": bool(c.get("secure", True)),
        }
        if c.get("expires"):
            item["expires"] = float(c["expires"])
        same_site = _SAME_SITE.get(str(c.get("same_site") or "").lower())
        if same_site:
            item["sameSite"] = same_site
        out.append(item)
    return out


class BrowserRuntime:
    """Owns the Playwright driver, a Chromium instance and one context."""

    def __init__(self, *, user_agent: str | None = None, locale: str = "en-MY") -> None:
        self.user_agent = user_agent
        self.locale = locale
        self._pw: Playwright | None = None
        self._browser: Browser | None = None
        self.context: BrowserContext | None = None

    async def start(self, cookies: list[dict[str, Any]] | None = None) -> "BrowserContext":
        try:
            from playwright.async_api import Error as PlaywrightError
            from playwright.async_api import async_playwright
        except ImportError as exc:  # pragma: no cover - depends on the image
            raise ConfigurationError(
                "Playwright is not installed; run this connector on the browser worker"
            ) from exc
        settings = get_settings()
        try:
            self._pw = await async_playwright().start()
            self._browser = await self._pw.chromium.launch(
                headless=settings.browser_headless,
                executable_path=settings.browser_executable_path or None,
            )
            self.context = await self._browser.new_context(
                user_agent=self.user_agent,
                locale=self.locale,
                viewport={"width": 1280, "height": 900},
            )
        except PlaywrightError as exc:
            await self.stop()
            raise ConnectorUnavailable(f"Browser failed to start: {exc}") from exc
        if cookies:
            await self.context.add_cookies(playwright_cookies(cookies))  # type: ignore[arg-type]
        return self.context

    async def stop(self) -> None:
        for closer in (self.context, self._browser):
            if closer is not None:
                try:
                    await closer.close()
                except Exception:  # already closed or crashed
                    log.debug("browser_close_failed")
        if self._pw is not None:
            await self._pw.stop()
        self._pw = self._browser = self.context = None


class JsonResponseCollector:
    """Collects JSON bodies of responses whose URL matches `predicate` (e.g. GraphQL calls)."""

    def __init__(self, predicate: Callable[[str], bool]) -> None:
        self.predicate = predicate
        self.payloads: list[Any] = []
        self._tasks: set[asyncio.Task[None]] = set()

    def on_response(self, response: "Response") -> None:
        if self.predicate(response.url):
            task = asyncio.create_task(self._read(response))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def _read(self, response: "Response") -> None:
        try:
            text = await response.text()
        except Exception:
            return
        self.payloads.extend(parse_json_lines(text))

    async def drain(self) -> None:
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)


def parse_json_lines(text: str) -> list[Any]:
    """JSON body, possibly prefixed with `for (;;);` or containing one object per line."""
    body = text.strip()
    if body.startswith("for (;;);"):
        body = body[len("for (;;);") :]
    try:
        return [json.loads(body)]
    except json.JSONDecodeError:
        pass
    out: list[Any] = []
    for line in body.splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out
