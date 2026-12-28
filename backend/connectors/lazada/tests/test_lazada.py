"""Lazada connector against synthetic catalog responses (expected structure)."""

from decimal import Decimal
from pathlib import Path

import httpx
import pytest
import respx

from connectors.base.exceptions import Blocked, ParseError
from connectors.base.models import SearchCriteria
from connectors.lazada.connector import LazadaConnector
from connectors.lazada.parser import parse_catalog

FIX = Path(__file__).parent / "fixtures"
URL = "https://www.lazada.com.my/catalog/"
CFG = {"min_request_interval_seconds": 0, "request_retries": 0}


def text(name: str) -> str:
    return (FIX / name).read_text()


async def test_catalog_items_are_normalized() -> None:
    c = LazadaConnector(CFG)
    items, has_more = parse_catalog(URL, text("catalog_page1.json"))
    assert has_more and len(items) == 2
    a = await c.normalize(items[0])
    assert a.external_id == "3567890123" and a.price == Decimal("4899.00")
    assert a.url == "https://www.lazada.com.my/products/apple-iphone-15-pro-i3567890123.html"
    assert a.location == "Selangor" and a.seller.name == "Apple Store"


def test_punish_page_blocks_and_html_is_a_parse_error() -> None:
    with pytest.raises(Blocked):
        parse_catalog(URL, text("punish.html"))
    with pytest.raises(Blocked):
        parse_catalog("https://www.lazada.com.my/_____tmd_____/punish?x=1", "{}")
    with pytest.raises(ParseError):
        parse_catalog(URL, "<html>new layout</html>")


@respx.mock
async def test_pages_until_total_is_reached() -> None:
    route = respx.get(URL).mock(
        side_effect=[
            httpx.Response(200, text=text("catalog_page1.json")),
            httpx.Response(200, text=text("catalog_page2.json")),
        ]
    )
    c = LazadaConnector({**CFG, "max_pages": 5})
    items = await c.search(SearchCriteria(keywords=["iphone"], price_max=Decimal(6000)))
    await c.close()
    assert [i["itemId"] for i in items] == ["3567890123", "3567890124", "3567890125"]
    assert route.call_count == 2
    p1, p2 = (call.request.url.params for call in route.calls)
    assert (p1["q"], p1["page"], p1["ajax"], p1["price"]) == ("iphone", "1", "true", "-6000")
    assert p2["page"] == "2"


@respx.mock
async def test_redirect_to_punish_page_is_blocked() -> None:
    respx.get(URL).mock(
        return_value=httpx.Response(
            302, headers={"Location": "https://www.lazada.com.my/_____tmd_____/punish"}
        )
    )
    respx.get("https://www.lazada.com.my/_____tmd_____/punish").mock(
        return_value=httpx.Response(200, text=text("punish.html"))
    )
    c = LazadaConnector(CFG)
    with pytest.raises(Blocked):
        await c.search(SearchCriteria(keywords=["iphone"]))
    await c.close()
