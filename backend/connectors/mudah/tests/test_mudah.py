"""Mudah.my connector against synthetic fixtures (expected page structure)."""

from decimal import Decimal
from pathlib import Path

import httpx
import pytest
import respx

from connectors.base.exceptions import Blocked, ParseError
from connectors.base.models import SearchCriteria, SearchLocation
from connectors.mudah.connector import MudahConnector
from connectors.mudah.parser import parse_search_page

FIX = Path(__file__).parent / "fixtures"
BASE = "https://www.mudah.my"
CFG = {"min_request_interval_seconds": 0, "request_retries": 0}


def fixture(name: str) -> str:
    return (FIX / name).read_text()


async def test_next_data_page_is_parsed_and_normalized() -> None:
    c = MudahConnector(CFG)
    raws = parse_search_page(fixture("search_next_data.html"), BASE)
    assert len(raws) == 2
    first = await c.normalize(raws[0])
    assert first.marketplace == "mudah" and first.external_id == "101234567"
    assert first.title == "iPhone 15 Pro 256GB Natural Titanium"
    assert first.price == Decimal("4200") and first.currency == "MYR"
    assert first.location == "Alor Setar, Kedah" and first.condition == "Used"
    assert first.url == "https://www.mudah.my/iphone-15-pro-256gb-101234567.htm"
    assert first.seller.name == "Ali" and first.source_created_at is not None
    second = await c.normalize(raws[1])
    assert second.image_url == "https://img.example/mudah/2.jpg"


async def test_json_ld_and_html_fallbacks() -> None:
    c = MudahConnector(CFG)
    (ld,) = parse_search_page(fixture("search_json_ld.html"), BASE)
    item = await c.normalize(ld)
    assert item.external_id == "102000001" and item.price == Decimal("2500")
    (html,) = parse_search_page(fixture("search_html_only.html"), BASE)
    item = await c.normalize(html)
    assert item.title == "Honda City 2019" and item.external_id == "103000001"


def test_unrecognised_page_is_a_parse_error() -> None:
    with pytest.raises(ParseError):
        parse_search_page("<html><body>Hello</body></html>", BASE)
    assert parse_search_page("<html>No ads found</html>", BASE) == []


@respx.mock
async def test_search_request_uses_region_query_and_page() -> None:
    route = respx.get(f"{BASE}/kedah/for-sale").mock(
        return_value=httpx.Response(200, text=fixture("search_next_data.html"))
    )
    c = MudahConnector({**CFG, "max_pages": 3, "price_max_param": "pe"})
    criteria = SearchCriteria(
        keywords=["iPhone 15 Pro"], price_max=Decimal(5000), location=SearchLocation(state="Kedah")
    )
    items = await c.search(criteria)
    await c.close()
    assert len(items) == 2
    # Page 2 repeats page 1 (fixture), so paging stops after it.
    assert route.call_count == 2
    p1, p2 = (call.request.url.params for call in route.calls)
    assert p1["q"] == "iPhone 15 Pro" and p1["pe"] == "5000" and "o" not in p1
    assert p2["o"] == "2"


@respx.mock
async def test_cloudflare_challenge_blocks_and_health_reports_it() -> None:
    respx.get(f"{BASE}/malaysia/for-sale").mock(
        return_value=httpx.Response(403, text="<title>Attention Required! | Cloudflare</title>")
    )
    c = MudahConnector(CFG)
    with pytest.raises(Blocked):
        await c.search(SearchCriteria(keywords=["x"]))
    health = await c.health_check()
    await c.close()
    assert health["status"] == "down" and health["reason"] == "blocked"


@respx.mock
async def test_health_ready_when_listings_parse() -> None:
    respx.get(f"{BASE}/malaysia/for-sale").mock(
        return_value=httpx.Response(200, text=fixture("search_next_data.html"))
    )
    c = MudahConnector(CFG)
    health = await c.health_check()
    await c.close()
    assert health == {"status": "ready", "query": "iphone", "parsed": 2, "valid": 2}
