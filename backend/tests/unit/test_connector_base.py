"""Shared connector infrastructure: HTTP fetcher, extract helpers, sessions, paging."""

import time
from decimal import Decimal
from typing import Any

import httpx
import pytest
import respx

from connectors.base.exceptions import (
    Blocked,
    ConfigurationError,
    ConnectorError,
    ConnectorTimeout,
    ConnectorUnavailable,
    RateLimited,
    SessionRequired,
)
from connectors.base.extract import (
    canonical_state,
    find_listing_dicts,
    parse_price,
    to_datetime,
)
from connectors.base.http import HttpFetcher, challenge_page
from connectors.base.http_connector import HttpConnector, HttpConnectorConfig, Page
from connectors.base.models import NormalizedListing, SearchCriteria
from connectors.mock.config import METADATA
from connectors.sessions import decrypt, encrypt, parse_cookies
from core.config import Settings

URL = "https://market.example/search"


def fetcher(**kw: Any) -> HttpFetcher:
    opts: dict[str, Any] = {
        "user_agent": "test",
        "min_interval_seconds": 0,
        "retry_backoff_seconds": 0,
    }
    opts.update(kw)
    return HttpFetcher("test", **opts)


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (429, RateLimited),
        (401, SessionRequired),
        (403, Blocked),
        (500, ConnectorUnavailable),
        (503, ConnectorUnavailable),
        (404, ConnectorError),
    ],
)
@respx.mock
async def test_status_mapping(status: int, error: type[Exception]) -> None:
    respx.get(URL).mock(return_value=httpx.Response(status, text="x", headers={"Retry-After": "7"}))
    f = fetcher(retries=0)
    with pytest.raises(error) as info:
        await f.get(URL)
    if status == 429:
        assert isinstance(info.value, RateLimited) and info.value.retry_after_seconds == 7
    await f.aclose()


@respx.mock
async def test_transient_errors_are_retried_then_succeed() -> None:
    route = respx.get(URL).mock(
        side_effect=[
            httpx.ConnectError("boom"),
            httpx.Response(502),
            httpx.Response(200, text="ok"),
        ]
    )
    f = fetcher(retries=2)
    result = await f.get(URL, params={"q": "phone", "empty": None})
    assert result.text == "ok" and route.call_count == 3 and f.requests_made == 3
    assert route.calls[0].request.url.params.get("q") == "phone"
    assert "empty" not in route.calls[0].request.url.params
    await f.aclose()


@respx.mock
async def test_timeout_maps_to_connector_timeout() -> None:
    respx.get(URL).mock(side_effect=httpx.ReadTimeout("slow"))
    f = fetcher(retries=0)
    with pytest.raises(ConnectorTimeout):
        await f.get(URL)
    await f.aclose()


@respx.mock
async def test_challenge_page_is_blocked_even_with_200() -> None:
    body = (
        "<html><title>Just a moment...</title><script src='/cdn-cgi/challenge-platform/x'></script>"
    )
    respx.get(URL).mock(return_value=httpx.Response(200, text=body))
    f = fetcher(block_detector=challenge_page)
    with pytest.raises(Blocked):
        await f.get(URL)
    await f.aclose()


def test_recaptcha_on_normal_page_is_not_a_block() -> None:
    page = httpx.Response(200, text='<div class="g-recaptcha"></div> listings')
    assert challenge_page(page, page.text) is None
    denied = httpx.Response(403, text='<div class="g-recaptcha"></div>')
    assert challenge_page(denied, denied.text) is not None


@respx.mock
async def test_requests_are_paced() -> None:
    respx.get(URL).mock(return_value=httpx.Response(200, text="ok"))
    f = fetcher(min_interval_seconds=0.2)
    start = time.monotonic()
    for _ in range(3):
        await f.get(URL)
    assert time.monotonic() - start >= 0.4
    await f.aclose()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("RM 1,234.50", Decimal("1234.50")),
        ("MYR1\u00a0200", Decimal("1200")),
        ("RM10 - RM20", Decimal("10")),
        (4200, Decimal("4200")),
        ("Free", Decimal("0")),
        ("Contact seller", None),
        (None, None),
        (-5, None),
    ],
)
def test_parse_price(value: object, expected: Decimal | None) -> None:
    assert parse_price(value) == expected


def test_states_and_dates() -> None:
    assert canonical_state("Alor Setar, Kedah") == "Kedah"
    assert canonical_state("Georgetown, Penang") == "Pulau Pinang"
    assert canonical_state("Overseas") is None
    assert to_datetime(1798400000).year == 2026  # type: ignore[union-attr]
    assert to_datetime(1798400000000) == to_datetime(1798400000)
    assert to_datetime("2026-12-27T10:00:00Z").isoformat() == "2026-12-27T10:00:00+00:00"  # type: ignore[union-attr]
    assert to_datetime("yesterday") is None


def test_find_listing_dicts_skips_nested_matches() -> None:
    data = {"a": [{"id": 1, "title": "Phone", "seller": {"id": 9, "title": "Mr"}}, {"id": 2}]}
    assert find_listing_dicts(data, id_keys=("id",), title_keys=("title",)) == [data["a"][0]]


def test_cookie_formats() -> None:
    extension = [
        {
            "name": "c_user",
            "value": "1",
            "domain": ".facebook.com",
            "expirationDate": 1900000000.5,
            "httpOnly": False,
            "secure": True,
            "sameSite": "no_restriction",
        },
    ]
    (c,) = parse_cookies(extension, ".facebook.com")
    assert c.expires == 1900000000.5 and c.same_site == "no_restriction"
    storage_state = {
        "cookies": [{"name": "xs", "value": "2", "domain": ".facebook.com", "expires": -1}]
    }
    (c,) = parse_cookies(storage_state, ".facebook.com")
    assert c.name == "xs" and c.expires is None
    header = parse_cookies("Cookie: c_user=1; xs=abc=def", ".facebook.com")
    assert [(x.name, x.value, x.domain) for x in header] == [
        ("c_user", "1", ".facebook.com"),
        ("xs", "abc=def", ".facebook.com"),
    ]
    with pytest.raises(ConfigurationError):
        parse_cookies([], ".facebook.com")
    with pytest.raises(ConfigurationError):
        parse_cookies([{"value": "x"}], ".facebook.com")


def test_session_encryption_depends_on_secret() -> None:
    a = Settings(auth_secret_key="a" * 40)
    b = Settings(auth_secret_key="b" * 40)
    token = encrypt({"cookies": [{"name": "xs", "value": "secret"}]}, a)
    assert "secret" not in token
    assert decrypt(token, a) == {"cookies": [{"name": "xs", "value": "secret"}]}
    assert decrypt(token, b) is None


class _Paged(HttpConnector):
    """Fake connector: page N returns `pages[N-1]`."""

    metadata = METADATA

    def __init__(self, pages: list[list[dict[str, Any]]], max_pages: int = 5) -> None:
        super().__init__({"base_url": "https://x.example", "max_pages": max_pages})
        self.pages = pages
        self.calls: list[tuple[str, int]] = []

    async def initialize(self) -> None:
        self.http = fetcher()

    async def fetch_page(self, term: str, criteria: SearchCriteria, page: int) -> Page:
        self.calls.append((term, page))
        items = self.pages[page - 1] if page <= len(self.pages) else []
        return Page(items=items, has_more=True)

    def item_key(self, raw: dict[str, Any]) -> str | None:
        return str(raw["id"])

    async def normalize(self, raw: dict[str, Any]) -> NormalizedListing:
        return NormalizedListing(marketplace="mock", external_id=str(raw["id"]), title="t")


async def test_paging_stops_when_a_page_brings_nothing_new() -> None:
    c = _Paged([[{"id": 1}, {"id": 2}], [{"id": 2}, {"id": 1}], [{"id": 3}]])
    items = await c.search(SearchCriteria(keywords=["a"]))
    assert [i["id"] for i in items] == [1, 2] and c.calls == [("a", 1), ("a", 2)]
    await c.close()


async def test_paging_respects_max_results_and_dedups_across_terms() -> None:
    c = _Paged([[{"id": 1}, {"id": 2}], [{"id": 3}, {"id": 4}]])
    items = await c.search(SearchCriteria(keywords=["a", "b"], max_results=3))
    assert [i["id"] for i in items] == [1, 2, 3]
    await c.close()


async def test_health_reports_degraded_when_nothing_parsed() -> None:
    c = _Paged([[]])
    assert (await c.health_check())["status"] == "degraded"
    c2 = _Paged([[{"id": 1}]])
    health = await c2.health_check()
    assert health["status"] == "ready" and health["valid"] == 1
    await c.close()
    await c2.close()


def test_config_validation() -> None:
    assert HttpConnectorConfig(base_url="https://x").max_pages == 2
    with pytest.raises(ConfigurationError):
        _Paged.validate_config({"base_url": "https://x", "max_pages": 0})
    with pytest.raises(ConfigurationError):
        _Paged.validate_config({"base_url": "https://x", "nope": 1})
