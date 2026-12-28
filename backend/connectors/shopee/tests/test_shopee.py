"""Shopee connector against synthetic API responses (expected structure)."""

import json
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
import respx

from connectors.base.exceptions import Blocked, ParseError
from connectors.base.models import SearchCriteria, SearchLocation
from connectors.shopee.connector import ShopeeConnector
from connectors.shopee.parser import parse_search_response

FIX = Path(__file__).parent / "fixtures"
API = "https://shopee.com.my/api/v4/search/search_items"
CFG = {"min_request_interval_seconds": 0, "request_retries": 0}
DATA = json.loads((FIX / "search_items.json").read_text())


async def test_items_are_normalized_with_scaled_price() -> None:
    c = ShopeeConnector(CFG)
    items, has_more = parse_search_response(DATA)
    assert has_more and len(items) == 2
    a = await c.normalize(items[0])
    assert a.external_id == "123456.23456789012"
    assert a.price == Decimal("4899.00") and a.location == "Kuala Lumpur"
    assert a.url == "https://shopee.com.my/product/123456/23456789012"
    assert a.image_url == "https://down-my.img.susercontent.com/file/my-11134207-abc"
    assert a.seller.name == "AppleZone" and a.source_created_at is not None
    b = await c.normalize(items[1])
    assert b.price == Decimal("9.90")


def test_error_codes_block_and_shape_changes_fail() -> None:
    with pytest.raises(Blocked):
        parse_search_response(json.loads((FIX / "blocked.json").read_text()))
    with pytest.raises(ParseError):
        parse_search_response({"error": 0, "data": {}})
    assert parse_search_response({"items": None, "nomore": True}) == ([], False)


@respx.mock
async def test_request_parameters_and_pagination() -> None:
    page2 = {"items": [], "nomore": True}
    route = respx.get(API).mock(
        side_effect=[httpx.Response(200, json=DATA), httpx.Response(200, json=page2)]
    )
    c = ShopeeConnector({**CFG, "page_size": 2})
    criteria = SearchCriteria(
        keywords=["iphone 15 pro"],
        price_min=Decimal(1000),
        price_max=Decimal(6000),
        location=SearchLocation(state="Kuala Lumpur"),
    )
    items = await c.search(criteria)
    await c.close()
    assert len(items) == 2 and route.call_count == 2
    p1, p2 = (call.request.url.params for call in route.calls)
    assert (p1["keyword"], p1["by"], p1["newest"], p1["limit"]) == (
        "iphone 15 pro",
        "ctime",
        "0",
        "2",
    )
    assert (p1["price_min"], p1["price_max"], p1["locations"]) == ("1000", "6000", "Kuala Lumpur")
    assert p2["newest"] == "2"
    assert route.calls[0].request.headers["Referer"].startswith("https://shopee.com.my/search")


@respx.mock
async def test_blocked_health() -> None:
    respx.get(API).mock(return_value=httpx.Response(200, json={"error": 90309999}))
    c = ShopeeConnector(CFG)
    health = await c.health_check()
    await c.close()
    assert health["status"] == "down" and health["reason"] == "blocked"
