"""Core engine: scheduler -> queue -> worker -> connector -> pipeline -> notifications."""

import asyncio
import time
import uuid
from typing import Any

import httpx
from sqlalchemy import text

from core.database import session_scope
from core.enums import WorkerQueue
from core.queue import get_valkey, queue_key
from tests.integration.conftest import (
    count,
    create_and_start,
    drain,
    make_due,
    mock_item,
    scheduler_tick,
    set_mock_config,
)
from workers import concurrency
from workers.jobs import ScanJob
from workers.worker import Worker

ITEMS = [
    mock_item("a1", "iPhone 15 Pro 256GB Natural", 1200),
    mock_item("a2", "iPhone 15 Pro 128GB", 950, cond="like_new"),
    mock_item("x1", "iPhone 15 Pro for parts", 300),  # excluded keyword + below min
    mock_item("x2", "iPhone 15 Pro Max sealed", 5000, cond="new"),  # above max
    mock_item("x3", "iPhone 15 Pro", 900, state="Johor"),  # wrong location
]


async def notif(event_type: str | None = None) -> int:
    if event_type:
        return await count("SELECT count(*) FROM notifications WHERE event_type = :t", t=event_type)
    return await count("SELECT count(*) FROM notifications")


async def run_once(search_id: str) -> None:
    await make_due(search_id)
    stats = await scheduler_tick()
    assert stats.runs_created == 1, stats
    await drain()


async def test_full_scan_flow(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    s = await create_and_start(client)
    stats = await scheduler_tick()
    assert stats.runs_created == 1 and len(stats.jobs) == 1
    assert await drain() == 1

    runs = (await client.get(f"/api/v1/searches/{s['id']}/runs")).json()
    assert runs["total"] == 1
    run = runs["items"][0]
    assert run["status"] == "completed"
    assert run["listings_found"] == 5 and run["new_matches"] == 2
    assert run["connectors"][0]["attempt"] == 1

    # Every seen listing is stored once; only matching ones are matched and notified.
    assert await count("SELECT count(*) FROM listings") == 5
    assert await count("SELECT count(*) FROM listing_matches") == 2
    assert await notif("new_listing") == 2
    assert await count("SELECT count(*) FROM listing_prices") == 5

    feed = (await client.get("/api/v1/listings", params={"search_id": s["id"]})).json()
    assert feed["total"] == 2
    titles = {x["title"] for x in feed["items"]}
    assert titles == {"iPhone 15 Pro 256GB Natural", "iPhone 15 Pro 128GB"}
    first = feed["items"][0]
    assert first["url"].startswith("https://mock.mp-scanner.invalid/item/")
    assert "utm_source" not in first["url"]
    assert first["best_deal_score"] > 0

    detail = (await client.get(f"/api/v1/listings/{first['id']}")).json()
    assert len(detail["price_history"]) == 1 and detail["watched"] is False
    r = await client.post(f"/api/v1/listings/{first['id']}/watch")
    assert r.status_code == 201
    r = await client.post(f"/api/v1/listings/{first['id']}/watch")
    assert r.status_code == 200
    assert (await client.get(f"/api/v1/listings/{first['id']}")).json()["watched"] is True

    inbox = (await client.get("/api/v1/notifications")).json()
    assert inbox["total"] == 2
    assert {n["event_type"] for n in inbox["items"]} == {"new_listing"}


async def test_rescan_does_not_duplicate(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    s = await create_and_start(client)
    await scheduler_tick()
    await drain()
    for _ in range(2):
        await run_once(s["id"])
    assert await count("SELECT count(*) FROM scan_runs WHERE status = 'completed'") == 3
    assert await count("SELECT count(*) FROM listings") == 5
    assert await count("SELECT count(*) FROM listing_prices") == 5  # unchanged prices not repeated
    assert await notif() == 2


async def test_price_drop_and_update_events(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    s = await create_and_start(client)
    await scheduler_tick()
    await drain()

    dropped = [mock_item("a1", "iPhone 15 Pro 256GB Natural", 1100), *ITEMS[1:]]
    await set_mock_config({"items": dropped})
    await run_once(s["id"])
    assert await notif("price_drop") == 1
    assert await count("SELECT count(*) FROM listing_prices") == 6

    await run_once(s["id"])  # same price again: nothing new
    assert await notif("price_drop") == 1

    # Price rises: history recorded, no alert.
    risen = [mock_item("a1", "iPhone 15 Pro 256GB Natural", 1150), *ITEMS[1:]]
    await set_mock_config({"items": risen})
    await run_once(s["id"])
    assert await notif("price_drop") == 1
    assert await count("SELECT count(*) FROM listing_prices") == 7

    # Content change -> listing_updated (enabled explicitly for this search).
    await client.patch(
        f"/api/v1/searches/{s['id']}",
        json={"notifications": ["new_listing", "price_drop", "listing_updated"]},
    )
    edited = [
        mock_item("a1", "iPhone 15 Pro 256GB Natural", 1150, body="Battery 100%"),
        *ITEMS[1:],
    ]
    await set_mock_config({"items": edited})
    await run_once(s["id"])
    assert await notif("listing_updated") == 1


async def test_one_listing_many_profiles(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    a = await create_and_start(client)
    b = await create_and_start(client, name="Second", keywords=["256GB"])
    stats = await scheduler_tick()
    assert stats.runs_created == 2
    await drain()
    assert await count("SELECT count(*) FROM listings") == 5
    assert (
        await count(
            "SELECT count(*) FROM listing_matches WHERE search_profile_id = :p",
            p=uuid.UUID(a["id"]),
        )
        == 2
    )
    assert (
        await count(
            "SELECT count(*) FROM listing_matches WHERE search_profile_id = :p",
            p=uuid.UUID(b["id"]),
        )
        == 1
    )
    assert await notif("new_listing") == 3
    feed = (await client.get("/api/v1/listings")).json()
    assert feed["total"] == 2  # each listing once in the combined feed


async def test_dedup_by_url_and_fingerprint_without_external_id(client: httpx.AsyncClient) -> None:
    # Same item reported with a different (unstable) ID but the same canonical URL.
    first = [mock_item("u1", "iPhone 15 Pro 256GB", 1000, link="https://m.example/i/9?utm_x=1")]
    await set_mock_config({"items": first})
    s = await create_and_start(client)
    await scheduler_tick()
    await drain()
    again = [mock_item("u1-b", "iPhone 15 Pro 256GB", 1000, link="https://m.example/i/9?ref=2")]
    await set_mock_config({"items": again})
    await run_once(s["id"])
    assert await count("SELECT count(*) FROM listings") == 1
    assert await notif("new_listing") == 1


async def test_scheduler_idempotent_slots_and_no_overlap(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    s = await create_and_start(client)
    assert (await scheduler_tick()).runs_created == 1
    assert (await scheduler_tick()).runs_created == 0  # next slot not yet due
    await make_due(s["id"])
    stats = await scheduler_tick()  # previous run still queued -> slot skipped
    assert stats.runs_created == 0 and stats.slots_skipped == 1
    assert await count("SELECT count(*) FROM scan_runs") == 1
    # Duplicate delivery of the same job is ignored.
    payload = await get_valkey().lindex(queue_key("http"), 0)
    job = ScanJob.loads(payload)
    await get_valkey().lpush(queue_key("http"), job.dumps())
    assert await drain() == 2
    assert await count("SELECT attempt FROM scan_run_connectors") == 1


async def test_missed_slots_collapse_after_downtime(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    s = await create_and_start(client)
    async with session_scope() as db:
        await db.execute(
            text(
                "UPDATE scan_schedules SET next_run_at = now() - interval '50 minutes' "
                "WHERE search_profile_id = :sid"
            ),
            {"sid": uuid.UUID(s["id"])},
        )
    stats = await scheduler_tick()
    assert stats.runs_created == 1
    assert await count("SELECT count(*) FROM scan_schedules WHERE next_run_at > now()") == 1


async def test_duration_expiry(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    s = await create_and_start(client, notifications=["search_expired"])
    async with session_scope() as db:
        await db.execute(
            text(
                "UPDATE scan_schedules SET ends_at = now() - interval '1 second', "
                "next_run_at = now() - interval '1 second' WHERE search_profile_id = :sid"
            ),
            {"sid": uuid.UUID(s["id"])},
        )
    stats = await scheduler_tick()
    assert stats.expired == 1 and stats.runs_created == 0
    body = (await client.get(f"/api/v1/searches/{s['id']}")).json()
    assert body["status"] == "expired" and body["schedule"]["status"] == "expired"
    assert (await scheduler_tick()).runs_created == 0
    assert await notif("search_expired") == 1
    # Restarting an expired search starts a fresh monitoring period.
    r = await client.post(f"/api/v1/searches/{s['id']}/start")
    assert r.json()["status"] == "active"
    assert (await scheduler_tick()).runs_created == 1


async def test_retry_with_backoff_then_success(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS, "fail_times": 2, "nonce": str(uuid.uuid4())})
    await create_and_start(client)
    await scheduler_tick()
    await drain()
    assert await count("SELECT count(*) FROM scan_errors WHERE retryable") == 2
    assert await count("SELECT attempt FROM scan_run_connectors") == 3
    assert await count("SELECT count(*) FROM scan_runs WHERE status = 'completed'") == 1
    assert await notif("new_listing") == 2


async def test_permanent_failure_emits_connector_error(client: httpx.AsyncClient) -> None:
    await set_mock_config(
        {"items": ITEMS, "fail_times": 5, "fail_retryable": False, "nonce": str(uuid.uuid4())}
    )
    await create_and_start(client)
    await scheduler_tick()
    await drain()
    assert await count("SELECT count(*) FROM scan_runs WHERE status = 'failed'") == 1
    assert await count("SELECT attempt FROM scan_run_connectors") == 1
    assert await notif("connector_error") == 1


async def test_connector_error_is_notified_once_per_cause_until_a_scan_succeeds(
    client: httpx.AsyncClient,
) -> None:
    failing = {"items": ITEMS, "fail_times": 99, "fail_retryable": False}
    await set_mock_config({**failing, "nonce": str(uuid.uuid4())}, max_attempts=1)
    first = await create_and_start(client, name="First")
    second = await create_and_start(client, name="Second")
    await scheduler_tick()  # both searches start now
    await drain()
    for _ in range(2):
        await run_once(first["id"])
        await run_once(second["id"])
    # Six failed scans over two searches, one cause: one alert.
    assert await count("SELECT count(*) FROM scan_runs WHERE status = 'failed'") == 6
    assert await notif("connector_error") == 1

    # Another cause is reported again.
    await set_mock_config({"items": ITEMS, "delay_seconds": 3}, timeout_seconds=1)
    await run_once(first["id"])
    assert await notif("connector_error") == 2

    # After a scan succeeds, the same failure is a new incident.
    await set_mock_config({"items": ITEMS}, timeout_seconds=120)
    await run_once(first["id"])
    await set_mock_config({**failing, "nonce": str(uuid.uuid4())})
    await run_once(first["id"])
    await run_once(second["id"])
    assert await notif("connector_error") == 3


async def test_job_timeout(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS, "delay_seconds": 3}, timeout_seconds=1, max_attempts=1)
    await create_and_start(client)
    await scheduler_tick()
    started = time.monotonic()
    await drain()
    assert time.monotonic() - started < 2.5
    errors = await count("SELECT count(*) FROM scan_errors WHERE error_type = 'ConnectorTimeout'")
    assert errors == 1
    assert await count("SELECT count(*) FROM scan_runs WHERE status = 'failed'") == 1


async def test_pause_stops_running_job_immediately(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS, "delay_seconds": 10})
    s = await create_and_start(client)
    await scheduler_tick()
    payload = await get_valkey().rpop(queue_key("http"))
    worker = Worker(get_valkey(), WorkerQueue.HTTP)
    task = asyncio.create_task(worker.process(ScanJob.loads(payload)))
    for _ in range(50):
        if await count("SELECT count(*) FROM scan_run_connectors WHERE status='running'"):
            break
        await asyncio.sleep(0.05)
    started = time.monotonic()
    r = await client.post(f"/api/v1/searches/{s['id']}/pause")
    assert r.status_code == 200
    await asyncio.wait_for(task, timeout=3)
    assert time.monotonic() - started < 1.5
    assert await count("SELECT count(*) FROM scan_runs WHERE status = 'paused'") == 1
    assert await count("SELECT count(*) FROM listings") == 0
    await make_due(s["id"])
    assert (await scheduler_tick()).runs_created == 0  # paused searches are not scheduled


async def test_recovery_after_worker_crash(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    await create_and_start(client, notifications=["new_listing", "scan_recovery"])
    await scheduler_tick()
    await get_valkey().delete(queue_key("http"))
    # Simulate a worker that claimed the job and died.
    async with session_scope() as db:
        await db.execute(
            text(
                "UPDATE scan_run_connectors SET status='running', attempt=1, "
                "started_at=now() - interval '10 minutes', "
                "deadline_at=now() - interval '9 minutes'"
            )
        )
    stats = await scheduler_tick()
    assert stats.recovered == 1
    assert await notif("scan_recovery") == 1
    await drain()
    assert await count("SELECT count(*) FROM scan_runs WHERE status = 'completed'") == 1
    assert await count("SELECT attempt FROM scan_run_connectors") == 2


async def test_lost_queue_entry_is_redispatched(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    await create_and_start(client)
    await scheduler_tick()
    await get_valkey().delete(queue_key("http"))  # e.g. Valkey restarted without persistence
    async with session_scope() as db:
        await db.execute(
            text("UPDATE scan_run_connectors SET enqueued_at = now() - interval '1 hour'")
        )
    stats = await scheduler_tick()
    assert stats.redispatched == 1
    await drain()
    assert await count("SELECT count(*) FROM scan_runs WHERE status = 'completed'") == 1


async def test_connector_concurrency_limit(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS}, concurrency=1)
    await create_and_start(client)
    await scheduler_tick()
    assert await concurrency.acquire(get_valkey(), "mock", "someone-else", 1, 60)
    payload = await get_valkey().rpop(queue_key("http"))
    await Worker(get_valkey(), WorkerQueue.HTTP).process(ScanJob.loads(payload))
    assert await count("SELECT count(*) FROM scan_run_connectors WHERE status='queued'") == 1
    assert await get_valkey().zcard("mps-test:delayed") == 1
    await concurrency.release(get_valkey(), "mock", "someone-else")
    await drain()
    assert await count("SELECT count(*) FROM scan_runs WHERE status = 'completed'") == 1


async def test_services_end_to_end_with_running_worker(client: httpx.AsyncClient) -> None:
    """Run the real worker loop in the background, as the worker service does."""
    await set_mock_config({"items": ITEMS})
    s = await create_and_start(client)
    worker = Worker(get_valkey(), WorkerQueue.HTTP)
    loop_task = asyncio.create_task(worker.run_forever())
    try:
        await scheduler_tick()
        for _ in range(100):
            runs: dict[str, Any] = (await client.get(f"/api/v1/searches/{s['id']}/runs")).json()
            if runs["items"] and runs["items"][0]["status"] == "completed":
                break
            await asyncio.sleep(0.05)
        assert runs["items"][0]["status"] == "completed"
    finally:
        worker.stop()
        await asyncio.wait_for(loop_task, timeout=5)
    assert await notif("new_listing") == 2
