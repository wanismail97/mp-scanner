"""Facebook Marketplace search URL and the browser search flow."""

from typing import Any
from urllib.parse import quote, urlencode

from connectors.base.browser import JsonResponseCollector
from connectors.base.exceptions import (
    Blocked,
    ConnectorTimeout,
    ConnectorUnavailable,
    SessionRequired,
)
from connectors.base.models import SearchCriteria
from connectors.facebook.config import FacebookConfig
from connectors.facebook.parser import embedded_payloads, is_checkpoint, looks_logged_out
from core.logging import get_logger

log = get_logger(__name__)


def location_for(cfg: FacebookConfig, criteria: SearchCriteria) -> str:
    state = criteria.location.state if criteria.location else None
    if state:
        for name, slug in cfg.locations.items():
            if name.lower() == state.lower():
                return slug
    return cfg.default_location


def search_url(cfg: FacebookConfig, term: str, criteria: SearchCriteria) -> str:
    path = cfg.search_path.format(location=quote(location_for(cfg, criteria)), query=quote(term))
    radius = cfg.default_radius_km
    if criteria.location and criteria.location.radius_km:
        radius = int(criteria.location.radius_km)
    params: dict[str, Any] = {"query": term, "sortBy": cfg.sort, "exact": "false", "radius": radius}
    if criteria.price_min is not None:
        params["minPrice"] = int(criteria.price_min)
    if criteria.price_max is not None:
        params["maxPrice"] = int(criteria.price_max)
    return f"{cfg.base_url.rstrip('/')}{path}?{urlencode(params)}"


def check_access(url: str, html: str) -> None:
    if is_checkpoint(url):
        raise Blocked("Facebook checkpoint: the account must be verified in a normal browser")
    if looks_logged_out(url, html):
        raise SessionRequired("Facebook session expired or invalid; set the cookies again")


async def run_search(page: Any, cfg: FacebookConfig, url: str) -> list[Any]:
    """Open the search page, scroll for more results and return all JSON payloads seen."""
    from playwright.async_api import Error as PlaywrightError
    from playwright.async_api import TimeoutError as PlaywrightTimeout

    collector = JsonResponseCollector(lambda u: "/api/graphql" in u)
    page.on("response", collector.on_response)
    timeout_ms = cfg.navigation_timeout_seconds * 1000
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        html = await page.content()
        check_access(page.url, html)
        for _ in range(cfg.max_scrolls):
            await page.mouse.wheel(0, 4000)
            await page.wait_for_timeout(cfg.scroll_wait_seconds * 1000)
        html = await page.content()
        check_access(page.url, html)
    except PlaywrightTimeout as exc:
        raise ConnectorTimeout(
            f"Facebook page did not load in {cfg.navigation_timeout_seconds}s"
        ) from exc
    except PlaywrightError as exc:
        raise ConnectorUnavailable(f"Browser error: {exc}") from exc
    await collector.drain()
    payloads = embedded_payloads(html) + collector.payloads
    log.info(
        "facebook_page_loaded",
        graphql_payloads=len(collector.payloads),
        embedded=len(payloads) - len(collector.payloads),
    )
    return payloads
