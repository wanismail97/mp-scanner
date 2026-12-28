"""Endpoints used by the web dashboard: scan history, watchlist, marketplace/connector settings."""

import httpx

from tests.integration.conftest import (
    count,
    create_and_start,
    drain,
    mock_item,
    scheduler_tick,
    set_mock_config,
)

ITEMS = [
    mock_item("a1", "iPhone 15 Pro 256GB", 1200),
    mock_item("a2", "iPhone 15 Pro 128GB", 950),
]


async def test_global_scan_history(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    a = await create_and_start(client, name="First")
    await create_and_start(client, name="Second")
    await scheduler_tick()
    await drain()
    r = await client.get("/api/v1/runs")
    page = r.json()
    assert page["total"] == 2
    assert {x["search_name"] for x in page["items"]} == {"First", "Second"}
    assert all(x["status"] == "completed" for x in page["items"])
    r = await client.get("/api/v1/runs", params={"search_id": a["id"]})
    assert r.json()["total"] == 1 and r.json()["items"][0]["search_id"] == a["id"]
    assert (await client.get("/api/v1/runs", params={"status": "failed"})).json()["total"] == 0
    assert (await client.get("/api/v1/runs", params={"status": "bogus"})).status_code == 422


async def test_watchlist_add_list_remove(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    await create_and_start(client)
    await scheduler_tick()
    await drain()
    feed = (await client.get("/api/v1/listings")).json()["items"]
    assert all(x["watched"] is False for x in feed)
    lid = feed[0]["id"]
    assert (await client.post(f"/api/v1/listings/{lid}/watch")).status_code == 201
    wl = (await client.get("/api/v1/watchlist")).json()
    assert wl["total"] == 1 and wl["items"][0]["listing"]["id"] == lid
    assert wl["items"][0]["listing"]["watched"] is True
    feed = {x["id"]: x for x in (await client.get("/api/v1/listings")).json()["items"]}
    assert feed[lid]["watched"] is True
    assert (await client.delete(f"/api/v1/listings/{lid}/watch")).status_code == 204
    assert (await client.get("/api/v1/watchlist")).json()["total"] == 0
    assert (await client.delete(f"/api/v1/listings/{lid}/watch")).status_code == 204


async def test_disable_marketplace(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    await create_and_start(client)
    r = await client.patch("/api/v1/marketplaces/mock", json={"enabled": False})
    assert r.status_code == 200 and r.json()["enabled"] is False
    # New searches cannot target a disabled marketplace; scheduled runs fail clearly.
    r = await client.post(
        "/api/v1/searches",
        json={"name": "x", "keywords": ["x"], "marketplaces": ["mock"]},
    )
    assert r.status_code == 422
    await scheduler_tick()
    assert await count("SELECT count(*) FROM scan_runs WHERE status = 'failed'") == 1
    assert (
        await client.patch("/api/v1/marketplaces/nope", json={"enabled": True})
    ).status_code == 404
    assert (await client.patch("/api/v1/marketplaces/mock", json={})).status_code == 422


async def test_update_connector_settings(client: httpx.AsyncClient) -> None:
    r = await client.patch(
        "/api/v1/connectors/mock", json={"concurrency": 3, "timeout_seconds": 60, "max_attempts": 5}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["concurrency"], body["timeout_seconds"], body["max_attempts"]) == (3, 60, 5)
    r = await client.patch("/api/v1/connectors/mock", json={"enabled": False})
    assert r.json()["enabled"] is False and r.json()["concurrency"] == 3
    bads: list[dict[str, object]] = [
        {"concurrency": 0},
        {"timeout_seconds": 1},
        {"max_attempts": 11},
        {"unknown": 1},
    ]
    for bad in bads:
        assert (await client.patch("/api/v1/connectors/mock", json=bad)).status_code == 422
