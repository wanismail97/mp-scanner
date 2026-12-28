"""Phase 4: marketplace connectors through the API, scheduler and worker."""

from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from sqlalchemy import select

from connectors.facebook.tests.test_facebook import CHROMIUM, fake_marketplace  # noqa: F401
from core.database import session_scope
from core.enums import WorkerQueue
from core.models import ConnectorSession, Listing, ScanRunConnector
from core.queue import get_valkey, queue_key
from workers.jobs import ScanJob
from workers.worker import Worker

from .conftest import create_and_start, drain, scheduler_tick

MUDAH_PAGE = (
    Path(__file__).parents[2] / "connectors/mudah/tests/fixtures/search_next_data.html"
).read_text()
FB_COOKIES = [
    {"name": "c_user", "value": "1000", "domain": ".facebook.com", "expirationDate": 1900000000},
    {
        "name": "xs",
        "value": "very-secret-value",
        "domain": ".facebook.com",
        "expirationDate": 1890000000,
    },
]


async def enable(
    client: httpx.AsyncClient, connector_id: str, config: dict[str, Any] | None = None
) -> None:
    assert (
        await client.patch(f"/api/v1/marketplaces/{connector_id}", json={"enabled": True})
    ).status_code == 200
    body: dict[str, Any] = {"enabled": True}
    if config is not None:
        body["config"] = config
    r = await client.patch(f"/api/v1/connectors/{connector_id}", json=body)
    assert r.status_code == 200, r.text


async def test_session_api_stores_encrypted_cookies_and_never_returns_values(
    client: httpx.AsyncClient,
) -> None:
    r = await client.get("/api/v1/connectors/facebook/session")
    assert r.status_code == 200 and r.json()["configured"] is False

    r = await client.put("/api/v1/connectors/facebook/session", json={"cookies": FB_COOKIES[:1]})
    assert r.status_code == 422 and "xs" in r.json()["error"]["message"]

    r = await client.put("/api/v1/connectors/facebook/session", json={"cookies": FB_COOKIES})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["configured"] and body["cookie_count"] == 2
    assert body["cookie_names"] == ["c_user", "xs"] and body["expires_at"].startswith("2029-")
    assert "very-secret-value" not in r.text

    async with session_scope() as s:
        rows = (await s.scalars(select(ConnectorSession))).all()
    assert len(rows) == 1 and "very-secret-value" not in str(rows[0].session_metadata)

    # Replacing keeps a single row.
    r = await client.put("/api/v1/connectors/facebook/session", json={"cookies": "c_user=2; xs=3"})
    assert r.status_code == 200 and r.json()["expires_at"] is None
    async with session_scope() as s:
        assert len((await s.scalars(select(ConnectorSession))).all()) == 1

    # Connectors without a login reject sessions.
    r = await client.put("/api/v1/connectors/mudah/session", json={"cookies": "a=b"})
    assert r.status_code == 422

    assert (await client.delete("/api/v1/connectors/facebook/session")).status_code == 204
    assert (await client.get("/api/v1/connectors/facebook/session")).json()["configured"] is False


async def test_connector_config_is_validated_and_shown_with_defaults(
    client: httpx.AsyncClient,
) -> None:
    r = await client.patch("/api/v1/connectors/mudah", json={"config": {"max_pages": 0}})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    r = await client.patch("/api/v1/connectors/mudah", json={"config": {"bogus": 1}})
    assert r.status_code == 422
    r = await client.patch("/api/v1/connectors/mudah", json={"config": {"max_pages": 4}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["config_overrides"] == {"max_pages": 4}
    assert body["config"]["max_pages"] == 4 and body["config"]["base_url"] == "https://www.mudah.my"
    r = await client.patch("/api/v1/connectors/mudah", json={"config": {}})
    assert r.json()["config"]["max_pages"] == 2


async def test_facebook_health_without_session_needs_no_browser(client: httpx.AsyncClient) -> None:
    await enable(client, "facebook")
    r = await client.get("/api/v1/connectors/facebook/health")
    assert r.json()["health_status"] == "down"
    assert r.json()["details"]["reason"] == "session_required"


@respx.mock
async def test_mudah_scan_end_to_end(client: httpx.AsyncClient) -> None:
    route = respx.get("https://www.mudah.my/kedah/for-sale").mock(
        return_value=httpx.Response(200, text=MUDAH_PAGE)
    )
    await enable(client, "mudah", {"min_request_interval_seconds": 0, "max_pages": 1})
    await create_and_start(
        client,
        keywords=["iPhone 15 Pro"],
        exclude_keywords=[],
        price_min=None,
        price_max=6000,
        condition=[],
        marketplaces=["mudah"],
    )
    await scheduler_tick()
    assert await drain() == 1
    assert route.call_count == 1
    async with session_scope() as s:
        listings = (await s.scalars(select(Listing).order_by(Listing.external_listing_id))).all()
        src = (await s.scalars(select(ScanRunConnector))).one()
    assert [x.external_listing_id for x in listings] == ["101234567", "101234568"]
    assert all(x.marketplace_id == "mudah" for x in listings)
    assert src.status == "completed" and src.listings_found == 2
    feed = (await client.get("/api/v1/listings?marketplace=mudah")).json()
    # Both match "iPhone 15 Pro" and the price limit; only the Kedah one matches the location.
    assert [x["external_id"] for x in feed["items"]] == ["101234567"]


@respx.mock
async def test_blocked_scan_fails_without_retry_and_marks_connector_down(
    client: httpx.AsyncClient,
) -> None:
    respx.get("https://www.mudah.my/kedah/for-sale").mock(
        return_value=httpx.Response(503, text="<html><title>Just a moment...</title></html>")
    )
    await enable(client, "mudah", {"min_request_interval_seconds": 0, "request_retries": 0})
    await create_and_start(client, marketplaces=["mudah"])
    await scheduler_tick()
    assert await drain() == 1  # no retry for a block
    async with session_scope() as s:
        src = (await s.scalars(select(ScanRunConnector))).one()
    assert src.status == "failed" and src.attempt == 1 and "Blocked" in (src.error or "")
    conn = {c["id"]: c for c in (await client.get("/api/v1/connectors")).json()}["mudah"]
    assert conn["health_status"] == "down" and conn["health_details"]["reason"] == "blocked"
    alerts = (await client.get("/api/v1/notifications?event_type=connector_error")).json()
    assert alerts["total"] == 1


@pytest.mark.skipif(CHROMIUM is None, reason="Playwright/Chromium not installed")
async def test_facebook_scan_runs_on_the_browser_worker(
    client: httpx.AsyncClient,
    fake_marketplace: str,  # noqa: F811 (fixture imported from the Facebook tests)
) -> None:
    await enable(
        client,
        "facebook",
        {"base_url": fake_marketplace, "max_scrolls": 1, "scroll_wait_seconds": 0.5},
    )
    # Cookies scoped to the local fake marketplace (the real site uses .facebook.com).
    r = await client.put(
        "/api/v1/connectors/facebook/session",
        json={
            "cookies": [
                {"name": "c_user", "value": "1", "domain": "127.0.0.1", "path": "/"},
                {"name": "xs", "value": "2", "domain": "127.0.0.1", "path": "/"},
            ]
        },
    )
    assert r.status_code == 200, r.text
    await create_and_start(
        client,
        keywords=["iPhone 15 Pro"],
        exclude_keywords=[],
        price_min=None,
        price_max=None,
        condition=[],
        location=None,
        marketplaces=["facebook"],
    )
    await scheduler_tick()
    valkey = get_valkey()
    assert await valkey.llen(queue_key(WorkerQueue.HTTP.value)) == 0
    payload = await valkey.rpop(queue_key(WorkerQueue.BROWSER.value))
    assert payload is not None
    await Worker(valkey, WorkerQueue.BROWSER).process(ScanJob.loads(payload))
    async with session_scope() as s:
        src = (await s.scalars(select(ScanRunConnector))).one()
        ids = sorted(str(x) for x in (await s.scalars(select(Listing.external_listing_id))).all())
    assert src.status == "completed", src.error
    assert ids == ["900000000000001", "900000000000003"]
