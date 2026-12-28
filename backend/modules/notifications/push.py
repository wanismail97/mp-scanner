"""Android push delivery through Firebase Cloud Messaging HTTP v1 (blueprint 9.2).

The sender authenticates with a Google service account: it signs a JWT assertion (RS256) and
exchanges it for a short-lived OAuth access token, which is cached until shortly before expiry.
"""

import asyncio
import json
import time
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol

import httpx
import jwt

from core.logging import get_logger

log = get_logger(__name__)

FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
ANDROID_CHANNEL_ID = "alerts"


@dataclass(frozen=True)
class PushMessage:
    token: str
    title: str
    body: str | None
    data: dict[str, str]


class PushOutcome(StrEnum):
    SENT = "sent"
    UNREGISTERED = "unregistered"  # token no longer valid: remove the device
    RETRY = "retry"  # transient: try again on a later pass
    FAILED = "failed"  # permanent for this message


@dataclass(frozen=True)
class PushResult:
    outcome: PushOutcome
    error: str | None = None


class PushSender(Protocol):
    async def send(self, message: PushMessage) -> PushResult: ...

    async def aclose(self) -> None: ...


@dataclass(frozen=True)
class ServiceAccount:
    project_id: str
    client_email: str
    private_key: str
    token_uri: str

    @classmethod
    def from_file(cls, path: str | Path) -> "ServiceAccount":
        data = json.loads(Path(path).read_text())
        return cls(
            project_id=data["project_id"],
            client_email=data["client_email"],
            private_key=data["private_key"],
            token_uri=data.get("token_uri", "https://oauth2.googleapis.com/token"),
        )


def build_fcm_body(message: PushMessage) -> dict[str, Any]:
    notification: dict[str, str] = {"title": message.title}
    if message.body:
        notification["body"] = message.body
    return {
        "message": {
            "token": message.token,
            "notification": notification,
            "data": message.data,
            "android": {
                "priority": "high",
                "notification": {"channel_id": ANDROID_CHANNEL_ID},
            },
        }
    }


def _error_code(response: httpx.Response) -> str:
    """FCM puts the specific code (e.g. UNREGISTERED) in error.details[].errorCode."""
    try:
        error = response.json().get("error", {})
    except ValueError:
        return ""
    for detail in error.get("details", []) or []:
        code = detail.get("errorCode")
        if code:
            return str(code)
    return str(error.get("status", ""))


class FcmSender:
    def __init__(
        self,
        account: ServiceAccount,
        *,
        endpoint: str = "https://fcm.googleapis.com",
        timeout_seconds: float = 10.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._account = account
        self._url = f"{endpoint.rstrip('/')}/v1/projects/{account.project_id}/messages:send"
        self._client = client or httpx.AsyncClient(timeout=timeout_seconds)
        self._token: str | None = None
        self._token_expires_at = 0.0
        self._lock = asyncio.Lock()

    async def _access_token(self) -> str:
        async with self._lock:
            if self._token and time.time() < self._token_expires_at - 60:
                return self._token
            now = int(time.time())
            assertion = jwt.encode(
                {
                    "iss": self._account.client_email,
                    "scope": FCM_SCOPE,
                    "aud": self._account.token_uri,
                    "iat": now,
                    "exp": now + 3600,
                },
                self._account.private_key,
                algorithm="RS256",
            )
            response = await self._client.post(
                self._account.token_uri,
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                    "assertion": assertion,
                },
            )
            response.raise_for_status()
            payload = response.json()
            self._token = str(payload["access_token"])
            self._token_expires_at = time.time() + float(payload.get("expires_in", 3600))
            return self._token

    async def send(self, message: PushMessage) -> PushResult:
        try:
            token = await self._access_token()
            response = await self._client.post(
                self._url,
                json=build_fcm_body(message),
                headers={"Authorization": f"Bearer {token}"},
            )
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            return PushResult(PushOutcome.RETRY, f"{type(exc).__name__}: {exc}")

        if response.status_code == 200:
            return PushResult(PushOutcome.SENT)
        code = _error_code(response)
        error = f"HTTP {response.status_code} {code}".strip()
        if response.status_code == 404 or code in {"UNREGISTERED", "SENDER_ID_MISMATCH"}:
            return PushResult(PushOutcome.UNREGISTERED, error)
        if response.status_code == 401:
            self._token = None  # force a fresh access token next time
            return PushResult(PushOutcome.RETRY, error)
        if response.status_code == 429 or response.status_code >= 500:
            return PushResult(PushOutcome.RETRY, error)
        return PushResult(PushOutcome.FAILED, error)

    async def aclose(self) -> None:
        await self._client.aclose()
