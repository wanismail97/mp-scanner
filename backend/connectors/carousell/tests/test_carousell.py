"""Carousell connector against synthetic fixtures (expected page structure)."""

from decimal import Decimal
from pathlib import Path

import httpx
import pytest
import respx

from connectors.base.exceptions import ParseError, RateLimited
from connectors.base.models import SearchCriteria
from connectors.carousell.connector import CarousellConnector
from connectors.carousell.parser import parse_search_page

FIX = Path(__file__).parent / "fixtures"
BASE = "https://www.carousell.com.my"
CFG = {"min_request_interval_seconds": 0, "request_retries": 0}
PAGE = (FIX / "search_initial_state.html").read_text()


async def test_cards_with_display_blocks_and_plain_fields() -> None:
    c = CarousellConnector(CFG)
    raws = parse_search_page(PAGE, BASE)
    a, b = [await c.normalize(r) for r in raws]
    assert a.external_id == "1311000001" and a.title == "iPhone 15 Pro 128GB"
    assert a.price == Decimal("3900") and a.condition == "Lightly used"
    assert a.url == f"{BASE}/p/1311000001/" and a.seller.name == "gadgetkl"
    assert a.source_created_at is not None and a.image_url == "https://media.example/c1.jpg"
    assert b.title == "iPhone 15 Pro case" and b.price == Decimal("25")
    assert b.condition == "Brand new" and b.image_url == "https://media.example/c2.jpg"


def test_html_link_fallback_and_layout_change() -> None:
    html = '<a href="/p/iphone-15-pro-1311000009/">iPhone 15 Pro</a>'
    (raw,) = parse_search_page(html, BASE)
    assert raw["id"] == "1311000009" and raw["url"] == f"{BASE}/p/iphone-15-pro-1311000009/"
    with pytest.raises(ParseError):
        parse_search_page("<html>Welcome</html>", BASE)


@respx.mock
async def test_request_path_sort_and_price() -> None:
    route = respx.get(f"{BASE}/search/iPhone%2015%20Pro").mock(
        return_value=httpx.Response(200, text=PAGE)
    )
    c = CarousellConnector(CFG)
    items = await c.search(
        SearchCriteria(keywords=["iPhone 15 Pro"], price_min=Decimal(100), price_max=Decimal(4000))
    )
    await c.close()
    assert len(items) == 2 and route.call_count == 1
    params = route.calls[0].request.url.params
    assert (
        params["sort_by"] == "3"
        and params["price_start"] == "100"
        and params["price_end"] == "4000"
    )


@respx.mock
async def test_rate_limit_is_retryable() -> None:
    respx.get(f"{BASE}/search/x").mock(
        return_value=httpx.Response(429, headers={"Retry-After": "30"})
    )
    c = CarousellConnector(CFG)
    with pytest.raises(RateLimited) as info:
        await c.search(SearchCriteria(keywords=["x"]))
    await c.close()
    assert info.value.retryable and info.value.retry_after_seconds == 30
