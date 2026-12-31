"""Several cookie sessions per connector: API, session limit setting, turn order, failures."""

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select, update

from connectors.facebook.tests.test_facebook import (  # noqa: F401
    CHROMIUM,
    _FakeMarketplace,
    fake_marketplace,
)
from connectors.sessions import add_session, pick_session
from core.database import session_scope
from core.enums import WorkerQueue
from core.models import ConnectorSession, ScanRunConnector, ScanSchedule
from core.queue import get_valkey, queue_key
from workers.jobs import ScanJob
from workers.worker import Worker

from .conftest import create_and_start, scheduler_tick
from .test_connectors_phase4 import enable

SESSIONS = "/api/v1/connectors/facebook/sessions"


def fb_cookies(
    user: str, *, secret: str = "very-secret-value", expires: int = 1890000000
) -> list[Any]:
    return [
        {"name": "c_user", "value": user, "domain": ".facebook.com", "expirationDate": 1900000000},
        {"name": "xs", "value": secret, "domain": ".facebook.com", "expirationDate": expires},
    ]


async def test_sessions_api_adds_lists_renames_and_deletes(client: httpx.AsyncClient) -> None:
    r = await client.get(SESSIONS)
    assert r.json() == {"limit": 5, "active": 0, "items": []}

    r = await client.post(SESSIONS, json={"cookies": fb_cookies("1")[:1]})
    assert r.status_code == 422 and "xs" in r.json()["error"]["message"]

    r = await client.post(SESSIONS, json={"cookies": fb_cookies("1")})
    assert r.status_code == 201, r.text
    first = r.json()
    assert first["label"] == "Session 1" and first["status"] == "active"
    assert first["cookie_names"] == ["c_user", "xs"] and first["expires_at"].startswith("2029-")
    assert "very-secret-value" not in r.text

    r = await client.post(SESSIONS, json={"label": "Akaun isteri", "cookies": "c_user=2; xs=3"})
    assert r.status_code == 201 and r.json()["expires_at"] is None
    second = r.json()

    listed = (await client.get(SESSIONS)).json()
    assert [s["label"] for s in listed["items"]] == ["Session 1", "Akaun isteri"]
    assert listed["active"] == 2 and "very-secret-value" not in str(listed)
    async with session_scope() as s:
        rows = (await s.scalars(select(ConnectorSession))).all()
    assert len(rows) == 2 and all("very-secret" not in str(r.session_metadata) for r in rows)

    r = await client.patch(f"{SESSIONS}/{second['id']}", json={"label": "Akaun 2"})
    assert r.status_code == 200 and r.json()["label"] == "Akaun 2"
    r = await client.patch(f"{SESSIONS}/{second['id']}", json={"label": ""})
    assert r.status_code == 422

    # Connectors without a login reject sessions; unknown ids are 404.
    r = await client.post("/api/v1/connectors/mudah/sessions", json={"cookies": "a=b"})
    assert r.status_code == 422
    r = await client.delete(f"/api/v1/connectors/mudah/sessions/{first['id']}")
    assert r.status_code == 404

    assert (await client.delete(f"{SESSIONS}/{first['id']}")).status_code == 204
    assert [s["label"] for s in (await client.get(SESSIONS)).json()["items"]] == ["Akaun 2"]


async def test_session_limit_is_set_in_settings(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/v1/settings/connector-sessions")).json() == {
        "limit": 5,
        "max_limit": 20,
    }
    for bad in (0, 21):
        r = await client.put("/api/v1/settings/connector-sessions", json={"limit": bad})
        assert r.status_code == 422
    r = await client.put("/api/v1/settings/connector-sessions", json={"limit": 2})
    assert r.status_code == 200 and r.json()["limit"] == 2

    for user in ("1", "2"):
        assert (await client.post(SESSIONS, json={"cookies": fb_cookies(user)})).status_code == 201
    r = await client.post(SESSIONS, json={"cookies": fb_cookies("3")})
    assert r.status_code == 409 and "limit reached (2)" in r.json()["error"]["message"]
    assert (await client.get(SESSIONS)).json()["limit"] == 2

    # Lowering the limit keeps the sessions already stored.
    await client.put("/api/v1/settings/connector-sessions", json={"limit": 1})
    assert len((await client.get(SESSIONS)).json()["items"]) == 2


async def test_scans_take_sessions_in_turn_and_skip_unusable_ones(
    client: httpx.AsyncClient,
) -> None:
    for user in ("A", "B", "C"):
        assert (await client.post(SESSIONS, json={"cookies": fb_cookies(user)})).status_code == 201

    async def next_user(*, mark_used: bool = True) -> str | None:
        async with session_scope() as s:
            picked = await pick_session(s, "facebook", mark_used=mark_used)
        return None if picked is None else picked.data["cookies"][0]["value"]

    # Health checks and test searches look without moving the turn on.
    assert await next_user(mark_used=False) == "A"
    assert [await next_user() for _ in range(4)] == ["A", "B", "C", "A"]

    # An expired session and one that cannot be decrypted are marked and skipped.
    async with session_scope() as s:
        await s.execute(
            update(ConnectorSession)
            .where(ConnectorSession.label == "Session 2")
            .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
        bad = await add_session(s, "facebook", {"cookies": []}, None, "Broken")
        bad.session_metadata = {**bad.session_metadata, "ciphertext": "not-a-fernet-token"}
        await s.execute(
            update(ConnectorSession)
            .where(ConnectorSession.label == "Broken")
            .values(last_used_at=datetime(2000, 1, 1, tzinfo=UTC))
        )
    assert [await next_user() for _ in range(3)] == ["C", "A", "C"]
    items = {s["label"]: s for s in (await client.get(SESSIONS)).json()["items"]}
    assert items["Session 2"]["status"] == "expired"
    assert items["Broken"]["status"] == "unreadable" and "MPS_AUTH_SECRET_KEY" in (
        items["Broken"]["last_error"] or ""
    )
    assert items["Session 1"]["use_count"] == 3 and items["Session 3"]["use_count"] == 3

    # New cookies make a session active again, in its old place.
    r = await client.patch(
        f"{SESSIONS}/{items['Session 2']['id']}", json={"cookies": fb_cookies("B2")}
    )
    assert r.json()["status"] == "active" and r.json()["last_error"] is None


LOCAL = {"domain": "127.0.0.1", "path": "/", "secure": False}


def local_cookies(user: str) -> list[dict[str, Any]]:
    return [{"name": "c_user", "value": user, **LOCAL}, {"name": "xs", "value": "x", **LOCAL}]


async def run_browser_scan() -> ScanRunConnector:
    """Run the next scan slot now on the browser worker; return its connector run."""
    async with session_scope() as s:
        await s.execute(update(ScanSchedule).values(next_run_at=func.now()))
    await scheduler_tick()
    valkey = get_valkey()
    payload = await valkey.rpop(queue_key(WorkerQueue.BROWSER.value))
    assert payload is not None
    job = ScanJob.loads(payload)
    _FakeMarketplace.users = []
    await Worker(valkey, WorkerQueue.BROWSER).process(job)
    async with session_scope() as s:
        return await s.get_one(ScanRunConnector, job.scan_run_connector_id)


@pytest.mark.skipif(CHROMIUM is None, reason="Playwright/Chromium not installed")
async def test_browser_scans_rotate_accounts_and_drop_a_rejected_one(
    client: httpx.AsyncClient,
    fake_marketplace: str,  # noqa: F811 (fixture imported from the Facebook tests)
) -> None:
    await enable(
        client,
        "facebook",
        {
            "base_url": fake_marketplace,
            "max_scrolls": 1,
            "scroll_wait_seconds": 0.2,
            "anywhere_locations": [],  # one page per scan
        },
    )
    for user in ("A", "B"):
        r = await client.post(SESSIONS, json={"label": user, "cookies": local_cookies(user)})
        assert r.status_code == 201, r.text
    # Cookies for another site: the fake marketplace sees no login and redirects to /login.
    r = await client.post(
        SESSIONS,
        json={
            "label": "Wrong site",
            "cookies": [{**c, "domain": "example.com"} for c in local_cookies("Z")],
        },
    )
    assert r.status_code == 201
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

    seen: list[set[str | None]] = []
    statuses = []
    for _ in range(5):
        src = await run_browser_scan()
        seen.append(set(_FakeMarketplace.users))
        statuses.append(src.status)
    # A, B, then the rejected session (scan fails, not retried with another account),
    # then A and B again: the rejected session is no longer used.
    assert seen == [{"A"}, {"B"}, {None}, {"A"}, {"B"}]
    assert statuses == ["completed", "completed", "failed", "completed", "completed"]

    items = {s["label"]: s for s in (await client.get(SESSIONS)).json()["items"]}
    assert items["Wrong site"]["status"] == "session_required"
    assert items["A"]["use_count"] == 2 and items["Wrong site"]["use_count"] == 1
    # The rejected session is reported once.
    alerts = (await client.get("/api/v1/notifications?event_type=connector_error")).json()
    assert alerts["total"] == 1 and "Wrong site" in alerts["items"][0]["body"]
    conn = {c["id"]: c for c in (await client.get("/api/v1/connectors")).json()}["facebook"]
    # Other sessions still work: degraded, not down.
    assert conn["health_status"] == "degraded"
    assert conn["health_details"]["session"] == "Wrong site"
    assert conn["health_details"]["active_sessions"] == 2


async def test_scans_without_an_active_session_are_notified_once(
    client: httpx.AsyncClient,
) -> None:
    await enable(client, "facebook")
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
    for _ in range(3):
        src = await run_browser_scan()
        assert src.status == "failed" and "No active Facebook session" in (src.error or "")
    alerts = (await client.get("/api/v1/notifications?event_type=connector_error")).json()
    assert alerts["total"] == 1
