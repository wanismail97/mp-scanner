"""Authentication: login, cookie/bearer access, logout, brute-force limit, CLI."""

import io
import sys

import httpx
import pytest

from core import cli
from tests.integration.conftest import OWNER_EMAIL, OWNER_PASSWORD, count


async def test_endpoints_require_authentication(anon_client: httpx.AsyncClient) -> None:
    for method, path in (
        ("GET", "/api/v1/searches"),
        ("GET", "/api/v1/listings"),
        ("GET", "/api/v1/runs"),
        ("GET", "/api/v1/watchlist"),
        ("GET", "/api/v1/notifications"),
        ("GET", "/api/v1/marketplaces"),
        ("GET", "/api/v1/connectors"),
        ("POST", "/api/v1/connectors/mock/test"),
        ("GET", "/api/v1/auth/me"),
    ):
        r = await anon_client.request(method, path)
        assert r.status_code == 401, (method, path, r.text)
        assert r.json()["error"]["code"] == "unauthorized"
    assert (await anon_client.get("/healthz")).status_code == 200


async def test_login_sets_httponly_cookie_and_returns_token(anon_client: httpx.AsyncClient) -> None:
    r = await anon_client.post(
        "/api/v1/auth/login", json={"email": "Owner@Example.com", "password": OWNER_PASSWORD}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["user"]["email"] == OWNER_EMAIL and body["token_type"] == "bearer"
    cookie = r.headers["set-cookie"].lower()
    assert "mps_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie
    me = await anon_client.get("/api/v1/auth/me")
    assert me.status_code == 200 and me.json()["last_login_at"] is not None

    # The token also works as a Bearer header (for the Android app).
    async with httpx.AsyncClient(transport=anon_client._transport, base_url="http://test") as c:
        r = await c.get(
            "/api/v1/searches", headers={"Authorization": f"Bearer {body['access_token']}"}
        )
        assert r.status_code == 200
        r = await c.get("/api/v1/searches", headers={"Authorization": "Bearer garbage"})
        assert r.status_code == 401


async def test_wrong_credentials(anon_client: httpx.AsyncClient) -> None:
    for creds in (
        {"email": OWNER_EMAIL, "password": "wrong"},
        {"email": "nobody@example.com", "password": OWNER_PASSWORD},
    ):
        r = await anon_client.post("/api/v1/auth/login", json=creds)
        assert r.status_code == 401
        assert r.json()["error"]["message"] == "Invalid email or password"


async def test_failed_login_limit(anon_client: httpx.AsyncClient) -> None:
    for _ in range(10):
        await anon_client.post("/api/v1/auth/login", json={"email": OWNER_EMAIL, "password": "x"})
    r = await anon_client.post(
        "/api/v1/auth/login", json={"email": OWNER_EMAIL, "password": OWNER_PASSWORD}
    )
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "too_many_requests"


async def test_logout_clears_cookie(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/v1/auth/me")).status_code == 200
    r = await client.post("/api/v1/auth/logout")
    assert r.status_code == 204
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_cli_create_user_and_set_password(
    anon_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO("a-long-password\n"))
    await cli.create_user("second@example.com", "Second", cli._read_password(True))
    assert await count("SELECT count(*) FROM users") == 2
    r = await anon_client.post(
        "/api/v1/auth/login", json={"email": "second@example.com", "password": "a-long-password"}
    )
    assert r.status_code == 200
    await cli.set_password("second@example.com", "another-long-password")
    r = await anon_client.post(
        "/api/v1/auth/login", json={"email": "second@example.com", "password": "a-long-password"}
    )
    assert r.status_code == 401
    monkeypatch.setattr(sys, "stdin", io.StringIO("short\n"))
    with pytest.raises(SystemExit):
        cli._read_password(True)
    with pytest.raises(SystemExit):
        await cli.create_user("second@example.com", None, "whatever-long")
