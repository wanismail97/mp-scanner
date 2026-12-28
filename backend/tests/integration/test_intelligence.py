"""Phase 5 through the API, scheduler and worker."""

from collections.abc import Iterator

import httpx
import pytest
import respx
from sqlalchemy import func, select, update

from api.routes.settings import get_keyword_suggester
from core.config import get_settings
from core.database import session_scope
from core.models import ListingMatch, Notification, ScanSchedule, User, Watchlist
from modules.ai.keywords import KeywordRequest, KeywordSuggestion, SuggestionError
from modules.notifications.telegram import TelegramSender, deliver_telegram
from tests.integration.conftest import (
    create_and_start,
    drain,
    mock_item,
    scheduler_tick,
    set_mock_config,
)

PRICES = [900, 1000, 1100, 1200, 1300]
BASE_ITEMS = [mock_item(f"m{i}", f"iPhone 15 Pro {i}", p) for i, p in enumerate(PRICES)]


async def run_scan(client: httpx.AsyncClient, items: list[dict], **search: object) -> str:  # type: ignore[type-arg]
    await set_mock_config({"items": items})
    body = await create_and_start(client, **search)
    await scheduler_tick()
    await drain()
    return str(body["id"])


async def rescan(items: list[dict]) -> None:  # type: ignore[type-arg]
    """Run the next scan slot now with a new mock catalog."""
    await set_mock_config({"items": items})
    async with session_scope() as s:
        await s.execute(update(ScanSchedule).values(next_run_at=func.now()))
    await scheduler_tick()
    await drain()


async def test_smart_deal_score_uses_market_after_enough_listings(
    client: httpx.AsyncClient,
) -> None:
    await run_scan(client, BASE_ITEMS, price_min=None, price_max=5000)
    async with session_scope() as s:
        first = (await s.scalars(select(ListingMatch))).all()
    # First scan: no market history yet -> range-based price score.
    assert {m.score_details["price_basis"] for m in first} == {"range"}

    deal = mock_item("cheap", "iPhone 15 Pro cheap", 700)
    await rescan([*BASE_ITEMS, deal])
    feed = (await client.get("/api/v1/listings?sort=deal_score")).json()["items"]
    top = feed[0]
    assert top["title"] == "iPhone 15 Pro cheap"
    details = top["matches"][0]["score_details"]
    assert details["price_basis"] == "market"
    assert details["market_median"] == "1100.00" and details["market_samples"] == 5
    assert details["price_vs_market_pct"] == pytest.approx(-36.4)
    assert top["matches"][0]["score_breakdown"]["price"] == 30


async def test_watchlist_price_drop_alert(client: httpx.AsyncClient) -> None:
    item = mock_item("w1", "iPhone 15 Pro", 1200)
    await run_scan(client, [item], price_min=None, price_max=5000)
    listing_id = (await client.get("/api/v1/listings")).json()["items"][0]["id"]
    assert (await client.post(f"/api/v1/listings/{listing_id}/watch")).status_code == 201
    # A second user watches it too, without any search.
    async with session_scope() as s:
        other = User(email="other@example.com", password_hash="x")
        s.add(other)
        await s.flush()
        s.add(Watchlist(user_id=other.id, listing_id=listing_id))
        other_id = other.id

    await rescan([mock_item("w1", "iPhone 15 Pro", 1000)])
    async with session_scope() as s:
        drops = (
            await s.scalars(select(Notification).where(Notification.event_type == "price_drop"))
        ).all()
    by_user = {n.user_id: n for n in drops}
    # Owner: one alert from the search (not duplicated by the watchlist). Other: watchlist alert.
    assert len(drops) == 2
    watch = by_user[other_id]
    assert watch.search_profile_id is None and watch.payload["source"] == "watchlist"
    assert watch.payload["previous_price"] == "1200.00" and "Watchlist" in (watch.body or "")


SEARCH = {
    "keywords": ["iPhone 15 Pro"],
    "exclude_keywords": ["case"],
    "price_max": 4000,
    "marketplaces": ["mock"],
    "interval_seconds": 600,
}


async def test_templates_crud_and_from_search(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/v1/templates", json={"name": "Phones", "criteria": SEARCH})
    assert r.status_code == 201, r.text
    tpl = r.json()
    assert (
        tpl["criteria"]["keywords"] == ["iPhone 15 Pro"] and tpl["criteria"]["price_max"] == "4000"
    )
    assert (
        await client.post("/api/v1/templates", json={"name": "Phones", "criteria": SEARCH})
    ).status_code == 409
    bad = {**SEARCH, "keywords": []}
    assert (
        await client.post("/api/v1/templates", json={"name": "X", "criteria": bad})
    ).status_code == 422

    r = await client.patch(f"/api/v1/templates/{tpl['id']}", json={"name": "Phones KL"})
    assert r.json()["name"] == "Phones KL"

    search = (await client.post("/api/v1/searches", json={"name": "S", **SEARCH})).json()
    r = await client.post(f"/api/v1/searches/{search['id']}/template", json={"name": "From search"})
    assert r.status_code == 201, r.text
    assert r.json()["criteria"]["exclude_keywords"] == ["case"]
    assert r.json()["criteria"]["interval_seconds"] == 600

    names = [t["name"] for t in (await client.get("/api/v1/templates")).json()]
    assert names == ["From search", "Phones KL"]
    # A template can be posted back as a new search.
    criteria = (await client.get("/api/v1/templates")).json()[0]["criteria"]
    assert (
        await client.post("/api/v1/searches", json={"name": "Again", **criteria})
    ).status_code == 201
    assert (await client.delete(f"/api/v1/templates/{tpl['id']}")).status_code == 204
    assert (await client.delete(f"/api/v1/templates/{tpl['id']}")).status_code == 404


async def test_compare_listings(client: httpx.AsyncClient) -> None:
    await run_scan(client, BASE_ITEMS[:3], price_min=None, price_max=5000)
    ids = [x["id"] for x in (await client.get("/api/v1/listings")).json()["items"]]
    r = await client.get("/api/v1/listings/compare", params=[("ids", i) for i in ids[:3]])
    assert r.status_code == 200, r.text
    body = r.json()
    assert [x["id"] for x in body] == ids[:3]
    assert all(len(x["price_history"]) == 1 for x in body)
    one = await client.get("/api/v1/listings/compare", params=[("ids", ids[0]), ("ids", ids[0])])
    assert one.status_code == 422


async def test_advanced_keywords_in_scan(client: httpx.AsyncClient) -> None:
    items = [
        mock_item("a", "Pro iPhone 15 case", 50),  # all words, but not the phrase
        mock_item("b", "iPhone 15 Pro Max", 1500),
        mock_item("c", "iPhone 15 Pro with charger", 1400),  # fuzzy exclusion "~chargr"
    ]
    await run_scan(
        client,
        items,
        keywords=['"iphone 15 pro"'],
        exclude_keywords=["~chargr"],
        price_min=None,
        price_max=5000,
    )
    titles = [x["title"] for x in (await client.get("/api/v1/listings")).json()["items"]]
    assert titles == ["iPhone 15 Pro Max"]
    r = await client.post("/api/v1/searches", json={"name": "bad", **SEARCH, "keywords": ['"*"']})
    assert r.status_code == 422


@pytest.fixture
def telegram_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("MPS_TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("MPS_TELEGRAM_API_BASE", "https://tg.example")
    get_settings.cache_clear()
    yield
    monkeypatch.delenv("MPS_TELEGRAM_BOT_TOKEN")
    monkeypatch.delenv("MPS_TELEGRAM_API_BASE")
    get_settings.cache_clear()


TG_URL = "https://tg.example/bot123:abc/sendMessage"


async def test_features_and_telegram_disabled_by_default(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/v1/features")).json() == {
        "telegram": False,
        "keyword_suggestions": False,
    }
    r = await client.get("/api/v1/settings/telegram")
    assert r.json() == {"available": False, "enabled": False, "chat_id": None}
    assert (await client.post("/api/v1/settings/telegram/test")).status_code == 503
    r = await client.post("/api/v1/searches/keyword-suggestions", json={"keywords": ["iphone"]})
    assert r.status_code == 503


@respx.mock
async def test_telegram_settings_test_and_delivery(
    client: httpx.AsyncClient, telegram_env: None
) -> None:
    route = respx.post(TG_URL).mock(return_value=httpx.Response(200, json={"ok": True}))
    assert (await client.get("/api/v1/features")).json()["telegram"] is True
    r = await client.put("/api/v1/settings/telegram", json={"enabled": True})
    assert r.status_code == 422
    r = await client.put(
        "/api/v1/settings/telegram", json={"enabled": True, "chat_id": "not a chat"}
    )
    assert r.status_code == 422
    r = await client.put("/api/v1/settings/telegram", json={"enabled": True, "chat_id": "987654"})
    assert r.json() == {"available": True, "enabled": True, "chat_id": "987654"}
    assert (await client.post("/api/v1/settings/telegram/test")).json() == {"ok": True}
    assert route.call_count == 1

    await run_scan(client, BASE_ITEMS[:2], price_min=None, price_max=5000)
    async with session_scope() as s:
        statuses = {n.telegram_status for n in (await s.scalars(select(Notification))).all()}
    assert statuses == {"pending"}
    async with session_scope() as s:
        stats = await deliver_telegram(s, TelegramSender(get_settings()), get_settings())
    assert stats.sent == 2
    texts = [httpx.Request("POST", TG_URL, content=c.request.content) for c in route.calls[1:]]
    assert all(b"New listing" in t.content for t in texts)
    async with session_scope() as s:
        rows = (await s.scalars(select(Notification))).all()
    assert {n.telegram_status for n in rows} == {"sent"}
    assert {n.status for n in rows} == {"pending"}  # push state untouched


@respx.mock
async def test_telegram_failures(client: httpx.AsyncClient, telegram_env: None) -> None:
    respx.post(TG_URL).mock(
        return_value=httpx.Response(400, json={"description": "Bad Request: chat not found"})
    )
    await client.put("/api/v1/settings/telegram", json={"enabled": True, "chat_id": "1"})
    r = await client.post("/api/v1/settings/telegram/test")
    assert r.status_code == 422 and "chat not found" in r.json()["error"]["message"]
    await run_scan(client, BASE_ITEMS[:1], price_min=None, price_max=5000)
    async with session_scope() as s:
        stats = await deliver_telegram(s, TelegramSender(get_settings()), get_settings())
    assert stats.failed == 1
    # Turned off: pending notifications are skipped, not sent.
    await client.put("/api/v1/settings/telegram", json={"enabled": False, "chat_id": "1"})
    await rescan([*BASE_ITEMS[:1], mock_item("z", "iPhone 15 Pro z", 999)])
    async with session_scope() as s:
        stats = await deliver_telegram(s, TelegramSender(get_settings()), get_settings())
    assert stats.skipped >= 1 and stats.sent == 0


class FakeSuggester:
    def __init__(self, fail: bool = False) -> None:
        self.fail, self.requests = fail, []  # type: ignore[var-annotated]

    async def suggest(self, request: KeywordRequest) -> list[KeywordSuggestion]:
        self.requests.append(request)
        if self.fail:
            raise SuggestionError("No usable output (refusal)")
        return [KeywordSuggestion("ip15 pro", "Common short form")]


async def test_keyword_suggestions_endpoint(client: httpx.AsyncClient) -> None:
    app = client._transport.app  # type: ignore[attr-defined]
    fake = FakeSuggester()
    app.dependency_overrides[get_keyword_suggester] = lambda: fake
    r = await client.post(
        "/api/v1/searches/keyword-suggestions",
        json={"name": "Phone", "keywords": ["iPhone 15 Pro"], "exclude_keywords": ["case"]},
    )
    assert r.status_code == 200, r.text
    assert r.json() == {"suggestions": [{"keyword": "ip15 pro", "reason": "Common short form"}]}
    assert fake.requests[0].exclude_keywords == ["case"]
    assert (await client.post("/api/v1/searches/keyword-suggestions", json={})).status_code == 422
    app.dependency_overrides[get_keyword_suggester] = lambda: FakeSuggester(fail=True)
    r = await client.post("/api/v1/searches/keyword-suggestions", json={"keywords": ["x1"]})
    assert r.status_code == 502
    app.dependency_overrides.clear()
