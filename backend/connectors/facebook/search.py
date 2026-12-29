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


def search_targets(cfg: FacebookConfig, criteria: SearchCriteria) -> list[tuple[str, int]]:
    """(location slug, radius km) pairs to search: one per area, or the "anywhere" places."""
    if criteria.location is None and not criteria.locations:
        if cfg.anywhere_locations:
            return [(slug, cfg.anywhere_radius_km) for slug in cfg.anywhere_locations]
        return [(cfg.default_location, cfg.default_radius_km)]
    targets: list[tuple[str, int]] = []
    for area in criteria.areas():
        loc = area.location
        radius = int(loc.radius_km) if loc and loc.radius_km else cfg.default_radius_km
        target = (location_for(cfg, area), min(radius, 500))
        if target not in targets:
            targets.append(target)
    return targets


def search_url(
    cfg: FacebookConfig,
    term: str,
    criteria: SearchCriteria,
    target: tuple[str, int] | None = None,
) -> str:
    location, radius = target or search_targets(cfg, criteria)[0]
    path = cfg.search_path.format(location=quote(location), query=quote(term))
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
