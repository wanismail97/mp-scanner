"""Fixtures for integration tests against real PostgreSQL + Valkey."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text, update

from connectors.sync import sync_connector_registry
from core.config import get_settings
from core.database import dispose_engine, get_engine, session_scope
from core.enums import WorkerQueue
from core.models import Base, Connector, User
from core.queue import close_valkey, get_valkey, queue_key
from core.security import hash_password
from main import create_app
from modules.scheduler.service import TickStats, tick
from workers.jobs import ScanJob
from workers.router import promote_due
from workers.worker import Worker


def _run_migrations() -> None:
    cfg = Config("alembic.ini")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session", autouse=True)
async def _database() -> AsyncIterator[None]:
    try:
        await get_valkey().ping()
        async with get_engine().connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f"PostgreSQL/Valkey not available: {exc}")
    await dispose_engine()
    await asyncio.to_thread(_run_migrations)
    yield
    await close_valkey()
    await dispose_engine()


@pytest.fixture(autouse=True)
async def _clean() -> AsyncIterator[None]:
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with session_scope() as s:
        await s.execute(text(f"TRUNCATE {tables} CASCADE"))
        await sync_connector_registry(s)
        s.add(User(email=OWNER_EMAIL, display_name="Owner", password_hash=OWNER_HASH))
    await get_valkey().flushdb()
    yield


OWNER_EMAIL = "owner@example.com"
OWNER_PASSWORD = "correct horse battery"
OWNER_HASH = hash_password(OWNER_PASSWORD)


@pytest.fixture
async def anon_client() -> AsyncIterator[httpx.AsyncClient]:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
async def client(anon_client: httpx.AsyncClient) -> httpx.AsyncClient:
    """Client logged in as the owner (session cookie)."""
    r = await anon_client.post(
        "/api/v1/auth/login", json={"email": OWNER_EMAIL, "password": OWNER_PASSWORD}
    )
    assert r.status_code == 200, r.text
    return anon_client


async def set_mock_config(config: dict[str, Any], **fields: Any) -> None:
    async with session_scope() as s:
        await s.execute(
            update(Connector).where(Connector.id == "mock").values(config=config, **fields)
        )


def mock_item(item_id: str, name: str, amount: float | None, **extra: Any) -> dict[str, Any]:
    return {
        "item_id": item_id,
        "name": name,
        "amount": amount,
        "state": extra.pop("state", "Kedah"),
        "cond": extra.pop("cond", "used"),
        "link": extra.pop("link", f"https://mock.mp-scanner.invalid/item/{item_id}?utm_source=x"),
        **extra,
    }


SEARCH_BODY: dict[str, Any] = {
    "name": "iPhone 15 Pro",
    "keywords": ["iPhone 15 Pro", "15 Pro 256GB"],
    "exclude_keywords": ["parts", "broken", "screen only"],
    "price_min": 500,
    "price_max": 1500,
    "currency": "MYR",
    "location": {"country": "MY", "state": "Kedah", "radius_km": 50},
    "condition": ["used", "new"],
    "marketplaces": ["mock"],
    "interval_seconds": 300,
    "duration_seconds": 86400,
}


async def create_and_start(client: httpx.AsyncClient, **overrides: Any) -> dict[str, Any]:
    body = {**SEARCH_BODY, **overrides}
    r = await client.post("/api/v1/searches", json=body)
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    r = await client.post(f"/api/v1/searches/{sid}/start")
    assert r.status_code == 200, r.text
    return dict(r.json())


async def scheduler_tick() -> TickStats:
    return await tick(get_valkey(), get_settings())


async def drain(worker: Worker | None = None, *, max_rounds: int = 50) -> int:
    """Process queued jobs (including due delayed retries) until the queues are empty."""
    worker = worker or Worker(get_valkey(), WorkerQueue.HTTP)
    valkey = get_valkey()
    processed = 0
    for _ in range(max_rounds):
        await promote_due(valkey)
        payload = await valkey.rpop(queue_key(WorkerQueue.HTTP.value))
        if payload is None:
            if await valkey.zcard(f"{get_settings().queue_prefix}:delayed"):
                await asyncio.sleep(0.06)
                continue
            break
        await worker.process(ScanJob.loads(payload))
        processed += 1
    return processed


async def make_due(search_id: str) -> None:
    """Pretend the next slot is due now (the scheduler uses the database clock)."""
    async with session_scope() as s:
        await s.execute(
            text(
                "UPDATE scan_schedules SET next_run_at = now() - interval '1 second' "
                "WHERE search_profile_id = :sid"
            ),
            {"sid": uuid.UUID(search_id)},
        )


async def count(sql: str, **params: Any) -> int:
    async with session_scope() as s:
        return int((await s.execute(text(sql), params)).scalar_one())
