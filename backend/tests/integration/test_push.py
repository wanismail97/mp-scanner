"""Devices, notification read state and push delivery (Phase 3)."""

import uuid
from dataclasses import dataclass, field

import httpx
from sqlalchemy import select, text

from core.config import get_settings
from core.database import session_scope
from core.models import Notification, User
from core.security import hash_password
from modules.notifications.delivery import deliver_pending
from modules.notifications.push import PushMessage, PushOutcome, PushResult
from tests.integration.conftest import (
    count,
    create_and_start,
    drain,
    mock_item,
    scheduler_tick,
    set_mock_config,
)

ITEMS = [
    mock_item("p1", "iPhone 15 Pro 256GB", 1200),
    mock_item("p2", "iPhone 15 Pro 128GB", 950),
]
TOKEN_A = "fcm-token-device-a-0123456789"
TOKEN_B = "fcm-token-device-b-0123456789"


@dataclass
class FakeSender:
    """Records messages; per-token outcomes default to SENT."""

    outcomes: dict[str, list[PushOutcome]] = field(default_factory=dict)
    sent: list[PushMessage] = field(default_factory=list)

    async def send(self, message: PushMessage) -> PushResult:
        queue = self.outcomes.get(message.token)
        outcome = queue.pop(0) if queue else PushOutcome.SENT
        if outcome is PushOutcome.SENT:
            self.sent.append(message)
        return PushResult(outcome, None if outcome is PushOutcome.SENT else outcome.value)

    async def aclose(self) -> None:
        return None


async def deliver(sender: FakeSender):  # type: ignore[no-untyped-def]
    async with session_scope() as s:
        return await deliver_pending(s, sender, get_settings())


async def scan_with_matches(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    await create_and_start(client)
    await scheduler_tick()
    await drain()


async def test_device_registration(
    client: httpx.AsyncClient, anon_client: httpx.AsyncClient
) -> None:
    r = await client.post("/api/v1/devices", json={"push_token": TOKEN_A, "name": "Pixel 9"})
    assert r.status_code == 201, r.text
    device = r.json()
    assert device["platform"] == "android" and device["name"] == "Pixel 9"
    assert "push_token" not in device
    r = await client.post("/api/v1/devices", json={"push_token": TOKEN_A, "name": "Pixel 9 Pro"})
    assert r.status_code == 200 and r.json()["id"] == device["id"]
    listed = (await client.get("/api/v1/devices")).json()
    assert [d["name"] for d in listed] == ["Pixel 9 Pro"]

    assert (await client.post("/api/v1/devices", json={"push_token": "x"})).status_code == 422
    assert (
        await client.post("/api/v1/devices", json={"push_token": TOKEN_B, "platform": "ios"})
    ).status_code == 422

    assert (await client.delete(f"/api/v1/devices/{device['id']}")).status_code == 204
    assert (await client.get("/api/v1/devices")).json() == []
    assert (await client.delete(f"/api/v1/devices/{device['id']}")).status_code == 204


async def test_token_moves_to_the_user_who_registers_it(client: httpx.AsyncClient) -> None:
    await client.post("/api/v1/devices", json={"push_token": TOKEN_A})
    async with session_scope() as s:
        s.add(User(email="second@example.com", password_hash=hash_password("second password!")))
    app_client = client
    await app_client.post("/api/v1/auth/logout")
    r = await app_client.post(
        "/api/v1/auth/login", json={"email": "second@example.com", "password": "second password!"}
    )
    token = r.json()["access_token"]
    r = await app_client.post(
        "/api/v1/devices",
        json={"push_token": TOKEN_A},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    assert await count("SELECT count(*) FROM devices") == 1
    assert (
        await count(
            "SELECT count(*) FROM devices d JOIN users u ON u.id = d.user_id "
            "WHERE u.email = 'second@example.com'"
        )
        == 1
    )


async def test_devices_require_auth(anon_client: httpx.AsyncClient) -> None:
    assert (
        await anon_client.post("/api/v1/devices", json={"push_token": TOKEN_A})
    ).status_code == 401
    assert (await anon_client.post("/api/v1/notifications/read-all")).status_code == 401


async def test_mark_read(client: httpx.AsyncClient) -> None:
    await scan_with_matches(client)
    inbox = (await client.get("/api/v1/notifications", params={"unread_only": True})).json()
    assert inbox["total"] == 2
    nid = inbox["items"][0]["id"]
    r = await client.post(f"/api/v1/notifications/{nid}/read")
    assert r.status_code == 200 and r.json()["read_at"] is not None
    first_read = r.json()["read_at"]
    assert (await client.post(f"/api/v1/notifications/{nid}/read")).json()["read_at"] == first_read
    assert (await client.get("/api/v1/notifications", params={"unread_only": True})).json()[
        "total"
    ] == 1
    assert (await client.post(f"/api/v1/notifications/{uuid.uuid4()}/read")).status_code == 404
    assert (await client.post("/api/v1/notifications/read-all")).json() == {"updated": 1}
    assert (await client.get("/api/v1/notifications", params={"unread_only": True})).json()[
        "total"
    ] == 0


async def test_scan_events_are_pushed_once_with_deep_links(client: httpx.AsyncClient) -> None:
    await client.post("/api/v1/devices", json={"push_token": TOKEN_A})
    await scan_with_matches(client)
    sender = FakeSender()
    stats = await deliver(sender)
    assert stats.sent == 2 and len(sender.sent) == 2
    assert {m.data["event_type"] for m in sender.sent} == {"new_listing"}
    listing_ids = {str(x["id"]) for x in (await client.get("/api/v1/listings")).json()["items"]}
    assert {m.data["url"] for m in sender.sent} == {
        f"mpscanner://listings/{i}" for i in listing_ids
    }
    assert all(m.token == TOKEN_A and m.title.startswith("New listing") for m in sender.sent)
    assert (
        await count(
            "SELECT count(*) FROM notifications WHERE status = 'sent' AND sent_at IS NOT NULL"
        )
        == 2
    )

    # A rescan with unchanged listings creates no events, so nothing is pushed again.
    await scheduler_tick()
    await client.get("/api/v1/listings")
    stats = await deliver(sender)
    assert stats.touched == 0 and len(sender.sent) == 2


async def test_no_device_skips_but_keeps_inbox(client: httpx.AsyncClient) -> None:
    await scan_with_matches(client)
    stats = await deliver(FakeSender())
    assert stats.skipped == 2
    inbox = (await client.get("/api/v1/notifications")).json()
    assert inbox["total"] == 2 and {n["status"] for n in inbox["items"]} == {"skipped"}


async def test_unregistered_token_is_removed(client: httpx.AsyncClient) -> None:
    await client.post("/api/v1/devices", json={"push_token": TOKEN_A})
    await client.post("/api/v1/devices", json={"push_token": TOKEN_B})
    await scan_with_matches(client)
    sender = FakeSender(outcomes={TOKEN_A: [PushOutcome.UNREGISTERED]})
    stats = await deliver(sender)
    assert stats.devices_removed == 1 and stats.sent == 2
    assert await count("SELECT count(*) FROM devices") == 1
    assert {m.token for m in sender.sent} == {TOKEN_B}


async def test_retry_then_fail_after_limit(client: httpx.AsyncClient) -> None:
    await client.post("/api/v1/devices", json={"push_token": TOKEN_A})
    await set_mock_config({"items": ITEMS[:1]})
    await create_and_start(client)
    await scheduler_tick()
    await drain()
    limit = get_settings().push_max_attempts
    sender = FakeSender(outcomes={TOKEN_A: [PushOutcome.RETRY] * limit})
    for _ in range(limit - 1):
        assert (await deliver(sender)).retried == 1
    assert (await deliver(sender)).failed == 1
    assert (
        await count(
            "SELECT count(*) FROM notifications "
            f"WHERE status = 'failed' AND delivery_attempts = {limit}"
        )
        == 1
    )
    assert (await deliver(sender)).touched == 0


async def test_retry_succeeds_on_next_pass(client: httpx.AsyncClient) -> None:
    await client.post("/api/v1/devices", json={"push_token": TOKEN_A})
    await set_mock_config({"items": ITEMS[:1]})
    await create_and_start(client)
    await scheduler_tick()
    await drain()
    sender = FakeSender(outcomes={TOKEN_A: [PushOutcome.RETRY]})
    assert (await deliver(sender)).retried == 1
    assert (await deliver(sender)).sent == 1


async def test_old_pending_notifications_are_not_pushed(client: httpx.AsyncClient) -> None:
    await client.post("/api/v1/devices", json={"push_token": TOKEN_A})
    await scan_with_matches(client)
    async with session_scope() as s:
        await s.execute(text("UPDATE notifications SET created_at = now() - interval '2 hours'"))
    sender = FakeSender()
    assert (await deliver(sender)).skipped == 2 and sender.sent == []


async def test_concurrent_passes_do_not_double_send(client: httpx.AsyncClient) -> None:
    await client.post("/api/v1/devices", json={"push_token": TOKEN_A})
    await scan_with_matches(client)
    sender = FakeSender()
    async with session_scope() as first:
        # Hold the row locks of a first pass while a second pass runs.
        locked = (
            await first.scalars(
                select(Notification).where(Notification.status == "pending").with_for_update()
            )
        ).all()
        assert len(locked) == 2
        assert (await deliver(sender)).touched == 0
    assert (await deliver(sender)).sent == 2 and len(sender.sent) == 2


async def test_scheduler_push_loop_delivers_and_stops(client: httpx.AsyncClient) -> None:
    import asyncio

    from modules.scheduler.main import build_push_sender, push_loop

    assert build_push_sender(get_settings()) is None  # disabled without a service account
    await client.post("/api/v1/devices", json={"push_token": TOKEN_A})
    await scan_with_matches(client)
    sender = FakeSender()
    stop = asyncio.Event()
    task = asyncio.create_task(push_loop(sender, get_settings(), stop))
    for _ in range(50):
        if len(sender.sent) == 2:
            break
        await asyncio.sleep(0.05)
    stop.set()
    await asyncio.wait_for(task, timeout=5)
    assert len(sender.sent) == 2
