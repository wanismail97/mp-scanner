"""Facebook Marketplace connector.

Unit tests use synthetic payloads (expected structure). The browser test runs the real
Playwright flow against a local server that imitates the Marketplace page: cookies are
required, results are embedded in the page and more arrive via /api/graphql/ on scroll.
"""

import json
import os
import re
import shutil
import threading
from collections.abc import Iterator
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, ClassVar

import pytest

from connectors.base.exceptions import Blocked, ConfigurationError, SessionRequired
from connectors.base.models import SearchCriteria, SearchLocation
from connectors.facebook.config import FacebookConfig
from connectors.facebook.connector import FacebookConnector
from connectors.facebook.parser import embedded_payloads, listing_nodes
from connectors.facebook.search import check_access, search_targets, search_url
from core.config import get_settings

FIX = Path(__file__).parent / "fixtures"
PAGE = (FIX / "search_page.html").read_text()
GRAPHQL = json.loads((FIX / "graphql_page2.json").read_text())
COOKIES = [
    {"name": "c_user", "value": "1000", "domain": ".facebook.com", "expirationDate": 1900000000},
    {"name": "xs", "value": "abc", "domain": ".facebook.com", "expirationDate": 1890000000},
    {"name": "datr", "value": "d", "domain": ".facebook.com"},
]


async def test_listing_nodes_from_embedded_and_graphql_payloads() -> None:
    nodes = listing_nodes([*embedded_payloads(PAGE), GRAPHQL])
    # Sold item skipped, duplicate across payloads kept once.
    assert [n["id"] for n in nodes] == ["900000000000001", "900000000000003"]
    item = await FacebookConnector().normalize(nodes[0])
    assert item.marketplace == "facebook" and item.title == "iPhone 15 Pro 256GB"
    assert item.price == Decimal("4300.00") and item.currency == "MYR"
    assert item.location == "Alor Setar, Kedah" and item.seller.name == "Seller 900000000000001"
    assert item.url == "https://www.facebook.com/marketplace/item/900000000000001/"
    assert item.image_url == "https://scontent.example/900000000000001.jpg"
    assert len(listing_nodes([*embedded_payloads(PAGE)], skip_sold=False)) == 2


def test_search_url_uses_location_radius_and_price() -> None:
    cfg = FacebookConfig()
    url = search_url(
        cfg,
        "iphone 15",
        SearchCriteria(
            keywords=["iphone 15"],
            price_min=Decimal(100),
            price_max=Decimal(5000),
            location=SearchLocation(state="Kedah", radius_km=20),
        ),
    )
    assert url.startswith(
        "https://www.facebook.com/marketplace/alor-setar-kedah/search/?query=iphone+15"
    )
    assert "minPrice=100" in url and "maxPrice=5000" in url and "radius=20" in url
    assert "sortBy=creation_time_descend" in url
    city_only = search_url(
        cfg, "x", SearchCriteria(keywords=["x"], location=SearchLocation(city="Somewhere"))
    )
    assert "/marketplace/kualalumpur/search/" in city_only and "radius=40" in city_only


def test_anywhere_covers_malaysia_with_the_widest_radius() -> None:
    cfg = FacebookConfig()
    assert search_targets(cfg, SearchCriteria(keywords=["x"])) == [
        ("kualalumpur", 500),
        ("kuching", 500),
        ("kotakinabalu", 500),
    ]
    url = search_url(cfg, "x", SearchCriteria(keywords=["x"]))
    assert "/marketplace/kualalumpur/search/" in url and "radius=500" in url
    narrow = FacebookConfig(anywhere_locations=[])
    assert search_targets(narrow, SearchCriteria(keywords=["x"])) == [("kualalumpur", 40)]


def test_each_search_area_gets_its_own_target() -> None:
    cfg = FacebookConfig()
    criteria = SearchCriteria(
        keywords=["x"],
        locations=[
            SearchLocation(state="Pahang"),
            SearchLocation(state="kedah", radius_km=20),
            SearchLocation(state="Pahang"),  # same target as the first: searched once
            SearchLocation(state="Sabah", radius_km=900),  # Facebook's widest radius is 500
        ],
    )
    assert search_targets(cfg, criteria) == [
        ("kuantan-pahang", 40),
        ("alor-setar-kedah", 20),
        ("kotakinabalu", 500),
    ]


def test_validate_session_requires_login_cookies() -> None:
    data = FacebookConnector.validate_session({"cookies": COOKIES})
    assert {c["name"] for c in data["cookies"]} == {"c_user", "xs", "datr"}
    assert data["expires_at"].startswith("2029-")  # earliest of c_user / xs
    with pytest.raises(ConfigurationError, match="xs"):
        FacebookConnector.validate_session({"cookies": COOKIES[:1]})
    header = FacebookConnector.validate_session({"cookies": "c_user=1; xs=2"})
    assert all(c["domain"] == ".facebook.com" for c in header["cookies"])


def test_access_checks() -> None:
    with pytest.raises(SessionRequired):
        check_access("https://www.facebook.com/login/?next=x", "")
    with pytest.raises(SessionRequired):
        check_access("https://www.facebook.com/marketplace/", (FIX / "login_page.html").read_text())
    with pytest.raises(Blocked):
        check_access("https://www.facebook.com/checkpoint/828281030927956/", "")
    check_access("https://www.facebook.com/marketplace/kl/search/", PAGE)


async def test_without_session_no_browser_is_started() -> None:
    c = FacebookConnector()
    health = await c.health_check()
    assert health["status"] == "down" and health["reason"] == "session_required"
    with pytest.raises(SessionRequired):
        await c.search(SearchCriteria(keywords=["x"]))
    assert c.runtime is None


# ------------------------------------------------------------------ browser flow


def _chromium() -> str | None:
    try:
        import playwright  # noqa: F401
    except ImportError:
        return None
    for candidate in (os.environ.get("MPS_BROWSER_EXECUTABLE_PATH"), "/opt/pw-browsers/chromium"):
        if candidate and (Path(candidate).exists() or shutil.which(candidate)):
            return candidate
    return None


CHROMIUM = _chromium()


class _FakeMarketplace(BaseHTTPRequestHandler):
    graphql_calls = 0
    pages: ClassVar[list[str]] = []
    users: ClassVar[list[str | None]] = []  # c_user cookie sent with each marketplace page

    def _send(
        self, status: int, body: str, ctype: str = "text/html", location: str | None = None
    ) -> None:
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if location:
            self.send_header("Location", location)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path.startswith("/marketplace/"):
            type(self).pages.append(self.path)
            user = re.search(r"c_user=([^;]+)", self.headers.get("Cookie") or "")
            type(self).users.append(user.group(1) if user else None)
            if user is None:
                self._send(302, "", location="/login/?next=marketplace")
                return
            self._send(200, PAGE)
        elif self.path.startswith("/login"):
            self._send(200, (FIX / "login_page.html").read_text())
        else:
            self._send(404, "not found")

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)
        if self.path.startswith("/api/graphql"):
            type(self).graphql_calls += 1
            self._send(200, "for (;;);" + json.dumps(GRAPHQL), "application/json")
        else:
            self._send(404, "not found")

    def log_message(self, *args: Any) -> None:
        return


@pytest.fixture
def fake_marketplace(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    assert CHROMIUM is not None
    monkeypatch.setenv("MPS_BROWSER_EXECUTABLE_PATH", CHROMIUM)
    get_settings.cache_clear()  # settings are cached; pick up the env var
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeMarketplace)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    _FakeMarketplace.graphql_calls = 0
    _FakeMarketplace.pages = []
    _FakeMarketplace.users = []
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    monkeypatch.delenv("MPS_BROWSER_EXECUTABLE_PATH")
    get_settings.cache_clear()


LOCAL_COOKIES = [
    {"name": "c_user", "value": "1000", "domain": "127.0.0.1", "path": "/", "secure": False},
    {"name": "xs", "value": "abc", "domain": "127.0.0.1", "path": "/", "secure": False},
]
FAST = {"max_scrolls": 2, "scroll_wait_seconds": 0.5, "navigation_timeout_seconds": 20}


@pytest.mark.skipif(CHROMIUM is None, reason="Playwright/Chromium not installed")
async def test_browser_search_collects_embedded_and_scrolled_results(fake_marketplace: str) -> None:
    c = FacebookConnector(
        {"base_url": fake_marketplace, **FAST}, session={"cookies": LOCAL_COOKIES}
    )
    raws = await c.search(
        SearchCriteria(keywords=["iphone 15 pro"], location=SearchLocation(state="Kedah"))
    )
    assert [r["id"] for r in raws] == ["900000000000001", "900000000000003"]
    assert _FakeMarketplace.graphql_calls >= 1
    assert c.runtime is None  # browser closed after the search
    health = await c.health_check()
    assert health["status"] == "ready" and health["valid"] == 2


@pytest.mark.skipif(CHROMIUM is None, reason="Playwright/Chromium not installed")
async def test_browser_search_visits_every_area_and_dedups(fake_marketplace: str) -> None:
    c = FacebookConnector(
        {"base_url": fake_marketplace, **FAST}, session={"cookies": LOCAL_COOKIES}
    )
    raws = await c.search(
        SearchCriteria(
            keywords=["iphone 15 pro"],
            locations=[SearchLocation(state="Kedah"), SearchLocation(state="Pahang")],
        )
    )
    visited = [p.split("?")[0] for p in _FakeMarketplace.pages]
    assert visited == [
        "/marketplace/alor-setar-kedah/search/",
        "/marketplace/kuantan-pahang/search/",
    ]
    # Both pages return the same listings; each is kept once.
    assert [r["id"] for r in raws] == ["900000000000001", "900000000000003"]
    assert c.runtime is None


@pytest.mark.skipif(CHROMIUM is None, reason="Playwright/Chromium not installed")
async def test_browser_search_detects_expired_session(fake_marketplace: str) -> None:
    stale = [{**LOCAL_COOKIES[1]}]  # no c_user -> server redirects to the login page
    c = FacebookConnector({"base_url": fake_marketplace, **FAST}, session={"cookies": stale})
    with pytest.raises(SessionRequired):
        await c.search(SearchCriteria(keywords=["iphone"]))
    assert c.runtime is None
