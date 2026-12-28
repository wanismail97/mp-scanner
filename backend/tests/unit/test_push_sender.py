"""FCM HTTP v1 sender: OAuth token exchange, message format and error mapping."""

import httpx
import jwt
import pytest
import respx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from modules.notifications.push import (
    ANDROID_CHANNEL_ID,
    FCM_SCOPE,
    FcmSender,
    PushMessage,
    PushOutcome,
    ServiceAccount,
)

TOKEN_URI = "https://oauth2.example.test/token"
FCM = "https://fcm.example.test"
SEND_URL = f"{FCM}/v1/projects/mps-test/messages:send"

_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PRIVATE_PEM = _key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode()
ACCOUNT = ServiceAccount(
    project_id="mps-test",
    client_email="push@mps-test.iam.gserviceaccount.com",
    private_key=PRIVATE_PEM,
    token_uri=TOKEN_URI,
)
MESSAGE = PushMessage(
    token="device-token-123",
    title="New listing: iPhone 15 Pro",
    body="MYR 1200.00",
    data={"url": "mpscanner://listings/abc", "event_type": "new_listing"},
)


def _sender() -> FcmSender:
    return FcmSender(ACCOUNT, endpoint=FCM, client=httpx.AsyncClient())


@respx.mock
async def test_sends_with_access_token_and_caches_it() -> None:
    token_route = respx.post(TOKEN_URI).respond(
        json={"access_token": "ya29.test", "expires_in": 3600}
    )
    send_route = respx.post(SEND_URL).respond(json={"name": "projects/mps-test/messages/1"})
    sender = _sender()
    assert (await sender.send(MESSAGE)).outcome is PushOutcome.SENT
    assert (await sender.send(MESSAGE)).outcome is PushOutcome.SENT
    assert token_route.call_count == 1  # access token is reused

    form = dict(httpx.QueryParams(token_route.calls[0].request.content.decode()))
    assert form["grant_type"] == "urn:ietf:params:oauth:grant-type:jwt-bearer"
    claims = jwt.decode(
        form["assertion"], _key.public_key(), algorithms=["RS256"], audience=TOKEN_URI
    )
    assert claims["iss"] == ACCOUNT.client_email and claims["scope"] == FCM_SCOPE

    request = send_route.calls[0].request
    assert request.headers["Authorization"] == "Bearer ya29.test"
    body = httpx.Response(200, content=request.content).json()["message"]
    assert body["token"] == "device-token-123"
    assert body["notification"] == {"title": MESSAGE.title, "body": MESSAGE.body}
    assert body["data"] == MESSAGE.data
    assert body["android"] == {
        "priority": "high",
        "notification": {"channel_id": ANDROID_CHANNEL_ID},
    }
    await sender.aclose()


@pytest.mark.parametrize(
    ("status", "error", "outcome"),
    [
        (
            404,
            {"status": "NOT_FOUND", "details": [{"errorCode": "UNREGISTERED"}]},
            PushOutcome.UNREGISTERED,
        ),
        (
            400,
            {"status": "INVALID_ARGUMENT", "details": [{"errorCode": "UNREGISTERED"}]},
            PushOutcome.UNREGISTERED,
        ),
        (
            403,
            {"status": "PERMISSION_DENIED", "details": [{"errorCode": "SENDER_ID_MISMATCH"}]},
            PushOutcome.UNREGISTERED,
        ),
        (429, {"status": "RESOURCE_EXHAUSTED"}, PushOutcome.RETRY),
        (503, {"status": "UNAVAILABLE"}, PushOutcome.RETRY),
        (400, {"status": "INVALID_ARGUMENT"}, PushOutcome.FAILED),
    ],
)
@respx.mock
async def test_error_mapping(status: int, error: dict[str, object], outcome: PushOutcome) -> None:
    respx.post(TOKEN_URI).respond(json={"access_token": "t", "expires_in": 3600})
    respx.post(SEND_URL).respond(status, json={"error": error})
    result = await _sender().send(MESSAGE)
    assert result.outcome is outcome
    assert result.error and str(status) in result.error


@respx.mock
async def test_unauthorized_refreshes_token_next_time() -> None:
    token_route = respx.post(TOKEN_URI).respond(json={"access_token": "t", "expires_in": 3600})
    send_route = respx.post(SEND_URL)
    send_route.side_effect = [httpx.Response(401, json={"error": {}}), httpx.Response(200, json={})]
    sender = _sender()
    assert (await sender.send(MESSAGE)).outcome is PushOutcome.RETRY
    assert (await sender.send(MESSAGE)).outcome is PushOutcome.SENT
    assert token_route.call_count == 2


@respx.mock
async def test_network_error_is_retryable() -> None:
    respx.post(TOKEN_URI).mock(side_effect=httpx.ConnectError("down"))
    result = await _sender().send(MESSAGE)
    assert result.outcome is PushOutcome.RETRY and "ConnectError" in (result.error or "")


def test_service_account_from_file(tmp_path: object) -> None:
    import json
    from pathlib import Path

    path = Path(str(tmp_path)) / "sa.json"
    path.write_text(
        json.dumps(
            {
                "type": "service_account",
                "project_id": "p",
                "client_email": "e@p.iam.gserviceaccount.com",
                "private_key": PRIVATE_PEM,
            }
        )
    )
    account = ServiceAccount.from_file(path)
    assert account.project_id == "p" and account.token_uri == "https://oauth2.googleapis.com/token"
