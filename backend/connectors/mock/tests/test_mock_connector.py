from decimal import Decimal

import pytest

from connectors.base.connector import MarketplaceConnector
from connectors.base.exceptions import ConfigurationError, ConnectorUnavailable, ParseError
from connectors.base.models import SearchCriteria, SearchLocation
from connectors.mock.connector import MockConnector
from connectors.mock.parser import parse_search_payload

CRITERIA = SearchCriteria(
    keywords=["iPhone 15 Pro"],
    price_min=Decimal("500"),
    price_max=Decimal("1500"),
    location=SearchLocation(state="Kedah"),
)


async def test_implements_interface() -> None:
    assert isinstance(MockConnector(), MarketplaceConnector)


async def test_generated_search_is_deterministic_and_normalizes() -> None:
    c = MockConnector({"items_per_keyword": 3})
    await c.initialize()
    a = await c.search(CRITERIA)
    b = await c.search(CRITERIA)
    assert a == b and len(a) == 3
    listing = await c.normalize(a[0])
    assert listing.marketplace == "mock"
    assert listing.raw["mock"] is True
    assert listing.price is not None and Decimal(500) <= listing.price <= Decimal(1500)
    assert listing.location == "Kedah"
    assert (await c.health_check())["status"] == "ready"


async def test_fixed_items_filtered_by_query() -> None:
    items = [
        {"item_id": "a", "name": "iPhone 15 Pro 256GB", "amount": 1000},
        {"item_id": "b", "name": "Galaxy S24", "amount": 900},
    ]
    c = MockConnector({"items": items})
    await c.initialize()
    found = await c.search(CRITERIA)
    assert [f["item_id"] for f in found] == ["a"]
    assert await c.get_listing("b") is not None


async def test_simulated_failures() -> None:
    c = MockConnector({"items": [], "fail_times": 1})
    await c.initialize()
    with pytest.raises(ConnectorUnavailable):
        await c.search(CRITERIA)
    assert await c.search(CRITERIA) == []
    p = MockConnector({"fail_times": 1, "fail_retryable": False, "items_per_keyword": 1})
    await p.initialize()
    with pytest.raises(ConfigurationError):
        await p.search(CRITERIA)


async def test_invalid_config_and_payload() -> None:
    with pytest.raises(ConfigurationError):
        await MockConnector({"items_per_keyword": -1}).initialize()
    with pytest.raises(ParseError):
        parse_search_payload({"status": "error"})
