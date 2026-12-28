"""API behaviour: validation, error format, request IDs, pagination, connectors."""

from typing import Any

import httpx

from tests.integration.conftest import SEARCH_BODY, count, create_and_start


async def test_create_and_get_search(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/v1/searches", json=SEARCH_BODY)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "draft"
    assert body["keywords"] == SEARCH_BODY["keywords"]
    assert body["exclude_keywords"] == SEARCH_BODY["exclude_keywords"]
    assert body["schedule"]["interval_seconds"] == 300
    assert body["schedule"]["status"] == "draft"
    assert body["location"] | SEARCH_BODY["location"] == body["location"]
    r = await client.get(f"/api/v1/searches/{body['id']}")
    assert r.status_code == 200 and r.json()["name"] == "iPhone 15 Pro"


async def test_validation_errors_use_consistent_format(client: httpx.AsyncClient) -> None:
    cases: list[dict[str, Any]] = [
        {**SEARCH_BODY, "keywords": [], "required_keywords": []},
        {**SEARCH_BODY, "price_min": 2000, "price_max": 100},
        {**SEARCH_BODY, "interval_seconds": 10},
        {**SEARCH_BODY, "condition": ["mint"]},
        {**SEARCH_BODY, "marketplaces": ["facebook"]},
    ]
    for body in cases:
        r = await client.post("/api/v1/searches", json=body, headers={"X-Request-ID": "req-123"})
        assert r.status_code == 422, (body, r.text)
        err = r.json()["error"]
        assert err["code"] == "validation_error"
        assert err["request_id"] == "req-123"
        assert r.headers["X-Request-ID"] == "req-123"


async def test_not_found_format_and_generated_request_id(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/v1/searches/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"
    assert len(r.headers["X-Request-ID"]) == 32


async def test_update_and_delete(client: httpx.AsyncClient) -> None:
    sid = (await client.post("/api/v1/searches", json=SEARCH_BODY)).json()["id"]
    r = await client.patch(
        f"/api/v1/searches/{sid}",
        json={"price_max": 1000, "exclude_keywords": ["cracked"], "duration_seconds": None},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["price_max"] == "1000.00"
    assert body["exclude_keywords"] == ["cracked"]
    assert body["keywords"] == SEARCH_BODY["keywords"]
    assert body["schedule"]["duration_seconds"] is None
    r = await client.patch(f"/api/v1/searches/{sid}", json={"price_min": 5000})
    assert r.status_code == 422
    assert (await client.delete(f"/api/v1/searches/{sid}")).status_code == 204
    assert (await client.get(f"/api/v1/searches/{sid}")).status_code == 404


async def test_lifecycle_commands(client: httpx.AsyncClient) -> None:
    s = await create_and_start(client)
    sid = s["id"]
    assert s["status"] == "active"
    sched = s["schedule"]
    assert sched["status"] == "active" and sched["starts_at"] and sched["ends_at"]
    assert (await client.post(f"/api/v1/searches/{sid}/resume")).status_code == 422
    r = await client.post(f"/api/v1/searches/{sid}/pause")
    assert r.json()["status"] == "paused"
    assert (await client.post(f"/api/v1/searches/{sid}/pause")).status_code == 422
    r = await client.post(f"/api/v1/searches/{sid}/resume")
    assert r.json()["status"] == "active"


async def test_pagination(client: httpx.AsyncClient) -> None:
    for i in range(5):
        await client.post("/api/v1/searches", json={**SEARCH_BODY, "name": f"s{i}"})
    r = await client.get("/api/v1/searches", params={"page": 2, "page_size": 2})
    page = r.json()
    assert page["total"] == 5 and page["page"] == 2 and len(page["items"]) == 2
    r = await client.get("/api/v1/searches", params={"page_size": 1000})
    assert r.json()["page_size"] == 100


async def test_marketplaces_and_connectors(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/v1/marketplaces")
    markets = {m["id"]: m for m in r.json()}
    assert set(markets) == {"facebook", "carousell", "mudah", "shopee", "lazada", "mock"}
    # Real marketplaces start disabled; only the mock marketplace is enabled.
    assert [k for k, m in markets.items() if m["enabled"]] == ["mock"]
    r = await client.get("/api/v1/connectors")
    conns = {c["id"]: c for c in r.json()}
    conn = conns["mock"]
    assert conn["available"] and conn["execution_strategy"] == "mock" and conn["enabled"]
    assert conn["supports_search"] is True
    assert conns["facebook"]["execution_strategy"] == "browser"
    assert conns["facebook"]["requires_session"] is True
    assert not any(c["enabled"] for k, c in conns.items() if k != "mock")
    r = await client.get("/api/v1/connectors/mock/health")
    assert r.status_code == 200 and r.json()["health_status"] == "ready"
    r = await client.get("/api/v1/connectors")
    assert {c["id"]: c for c in r.json()}["mock"]["health_status"] == "ready"
    # A disabled connector is not contacted by a health check.
    r = await client.get("/api/v1/connectors/shopee/health")
    assert r.json()["health_status"] == "disabled"
    assert (await client.get("/api/v1/connectors/nope/health")).status_code == 404


async def test_connector_test_is_dry_run(client: httpx.AsyncClient) -> None:
    r = await client.post(
        "/api/v1/connectors/mock/test",
        json={"keywords": ["iPhone 15 Pro"], "price_min": 500, "price_max": 1500, "max_results": 3},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] and len(body["results"]) == 3
    assert all(x["marketplace"] == "mock" for x in body["results"])
    assert await count("SELECT count(*) FROM listings") == 0


async def test_healthz(client: httpx.AsyncClient) -> None:
    r = await client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok", "valkey": "ok"}
