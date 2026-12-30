"""User-provided connector sessions (cookies), stored encrypted in `connector_sessions`.

Cookies are encrypted with Fernet (AES-128-CBC + HMAC-SHA256). The key is derived from
`MPS_AUTH_SECRET_KEY` with HKDF, so changing that secret makes stored sessions unreadable
(they must then be set again). Cookie values are never returned by the API or logged.

A connector can hold several sessions (up to the limit in Settings). Scans use them in turn:
each scan takes the active session that was used least recently. A session that expires, needs
a new login or is blocked stops being used until its cookies are replaced. A failed scan is not
retried with another session; the next scheduled scan simply takes the next one.
"""

import base64
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from connectors.base.exceptions import ConfigurationError
from core.config import Settings, get_settings
from core.logging import get_logger
from core.models import ConnectorSession

log = get_logger(__name__)

_HKDF_INFO = b"mp-scanner connector sessions v1"


class StoredCookie(BaseModel):
    name: str = Field(min_length=1, max_length=256)
    value: str = Field(max_length=8192)
    domain: str = Field(min_length=1, max_length=255)
    path: str = "/"
    expires: float | None = None  # unix seconds; None = session cookie
    http_only: bool = False
    secure: bool = True
    same_site: str | None = None


def _fernet(settings: Settings | None = None) -> Fernet:
    secret = (settings or get_settings()).auth_secret_key.encode()
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=_HKDF_INFO).derive(secret)
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt(data: dict[str, Any], settings: Settings | None = None) -> str:
    return _fernet(settings).encrypt(json.dumps(data).encode()).decode()


def decrypt(token: str, settings: Settings | None = None) -> dict[str, Any] | None:
    try:
        value = json.loads(_fernet(settings).decrypt(token.encode()))
    except (InvalidToken, ValueError):
        return None
    return value if isinstance(value, dict) else None


def parse_cookies(payload: Any, default_domain: str) -> list[StoredCookie]:
    """Accept the common export formats.

    - a list of cookie objects (browser extensions such as Cookie-Editor, or Playwright):
      `name`, `value`, `domain`, `path`, `expirationDate`/`expires`, `httpOnly`, `secure`,
      `sameSite`
    - `{"cookies": [...]}` (Playwright `storage_state`)
    - a `Cookie:` header string `"name=value; name2=value2"` (domain = `default_domain`)
    """
    if isinstance(payload, dict) and "cookies" in payload:
        payload = payload["cookies"]
    if isinstance(payload, str):
        parts = [p.strip() for p in payload.removeprefix("Cookie:").split(";") if "=" in p]
        payload = [
            {"name": k.strip(), "value": v.strip(), "domain": default_domain}
            for k, v in (p.split("=", 1) for p in parts)
        ]
    if not isinstance(payload, list) or not payload:
        raise ConfigurationError("Expected a non-empty list of cookies or a Cookie header string")
    out: list[StoredCookie] = []
    try:
        for raw in payload:
            if not isinstance(raw, dict):
                raise ConfigurationError("Each cookie must be an object")
            expires = raw.get("expirationDate", raw.get("expires"))
            out.append(
                StoredCookie(
                    name=raw.get("name", ""),
                    value=str(raw.get("value", "")),
                    domain=raw.get("domain") or default_domain,
                    path=raw.get("path") or "/",
                    expires=float(expires)
                    if isinstance(expires, int | float) and expires > 0
                    else None,
                    http_only=bool(raw.get("httpOnly", raw.get("http_only", False))),
                    secure=bool(raw.get("secure", True)),
                    same_site=raw.get("sameSite") or raw.get("same_site"),
                )
            )
    except ValidationError as exc:
        raise ConfigurationError("Invalid cookie", details={"errors": exc.errors()}) from exc
    return out


class SessionStatus(StrEnum):
    ACTIVE = "active"
    EXPIRED = "expired"
    SESSION_REQUIRED = "session_required"
    BLOCKED = "blocked"
    UNREADABLE = "unreadable"


@dataclass(frozen=True)
class PickedSession:
    id: uuid.UUID
    label: str
    data: dict[str, Any]


def _metadata(data: dict[str, Any]) -> dict[str, Any]:
    cookies = data.get("cookies") or []
    return {
        "v": 1,
        "ciphertext": encrypt(data),
        "cookie_names": sorted({c["name"] for c in cookies}),
        "cookie_count": len(cookies),
    }


async def list_sessions(session: AsyncSession, connector_id: str) -> list[ConnectorSession]:
    """Sessions of a connector in the order they were added."""
    rows = await session.scalars(
        select(ConnectorSession)
        .where(ConnectorSession.connector_id == connector_id)
        .order_by(ConnectorSession.created_at, ConnectorSession.id)
    )
    return list(rows)


async def count_sessions(session: AsyncSession, connector_id: str) -> int:
    return int(
        await session.scalar(
            select(func.count())
            .select_from(ConnectorSession)
            .where(ConnectorSession.connector_id == connector_id)
        )
        or 0
    )


async def get_session(
    session: AsyncSession, connector_id: str, session_id: uuid.UUID
) -> ConnectorSession | None:
    row = await session.get(ConnectorSession, session_id)
    return row if row is not None and row.connector_id == connector_id else None


async def add_session(
    session: AsyncSession,
    connector_id: str,
    data: dict[str, Any],
    expires_at: datetime | None,
    label: str = "",
) -> ConnectorSession:
    """Store one more session for a connector. The caller checks the session limit."""
    row = ConnectorSession(
        connector_id=connector_id,
        label=label or f"Session {await count_sessions(session, connector_id) + 1}",
        status=SessionStatus.ACTIVE.value,
        session_metadata=_metadata(data),
        expires_at=expires_at,
    )
    session.add(row)
    await session.flush()
    return row


def replace_cookies(
    row: ConnectorSession, data: dict[str, Any], expires_at: datetime | None
) -> None:
    """New cookies for an existing session: it becomes active again, keeping its place."""
    row.session_metadata = _metadata(data)
    row.expires_at = expires_at
    row.status = SessionStatus.ACTIVE.value
    row.last_error = None


async def delete_session(
    session: AsyncSession, connector_id: str, session_id: uuid.UUID | None = None
) -> int:
    """Delete one session, or every session of the connector when `session_id` is None."""
    stmt = delete(ConnectorSession).where(ConnectorSession.connector_id == connector_id)
    if session_id is not None:
        stmt = stmt.where(ConnectorSession.id == session_id)
    result = await session.execute(stmt)
    return int(getattr(result, "rowcount", 0) or 0)


async def pick_session(
    session: AsyncSession, connector_id: str, *, mark_used: bool = True
) -> PickedSession | None:
    """The next session in turn: the active one used least recently (never used first).

    With `mark_used` (scans) the session is recorded as used, which moves the turn on; health
    checks and test searches pass False so they do not change the order. Expired and unreadable
    sessions found on the way are marked and skipped.
    """
    stmt = (
        select(ConnectorSession)
        .where(
            ConnectorSession.connector_id == connector_id,
            ConnectorSession.status == SessionStatus.ACTIVE.value,
        )
        .order_by(
            ConnectorSession.last_used_at.asc().nulls_first(),
            ConnectorSession.created_at,
            ConnectorSession.id,
        )
    )
    if mark_used:
        stmt = stmt.with_for_update(skip_locked=True)
    now = datetime.now(UTC)
    for row in (await session.scalars(stmt)).all():
        if row.expires_at is not None and row.expires_at <= now:
            row.status = SessionStatus.EXPIRED.value
            log.info("connector_session_expired", connector_id=connector_id, label=row.label)
            continue
        token = (row.session_metadata or {}).get("ciphertext")
        data = decrypt(token) if isinstance(token, str) else None
        if data is None:
            row.status = SessionStatus.UNREADABLE.value
            row.last_error = "Cannot decrypt: MPS_AUTH_SECRET_KEY changed. Paste the cookies again."
            log.warning("connector_session_unreadable", connector_id=connector_id, label=row.label)
            continue
        if mark_used:
            row.last_used_at = now
            row.use_count += 1
        return PickedSession(id=row.id, label=row.label, data=data)
    return None


async def mark_session_failed(
    session: AsyncSession, session_id: uuid.UUID, status: SessionStatus, error: str
) -> int:
    """Stop using a session after the marketplace rejected it. Returns active sessions left."""
    row = await session.get(ConnectorSession, session_id, with_for_update=True)
    if row is None:
        return 0
    row.status = status.value
    row.last_error = error[:500]
    return int(
        await session.scalar(
            select(func.count())
            .select_from(ConnectorSession)
            .where(
                ConnectorSession.connector_id == row.connector_id,
                ConnectorSession.status == SessionStatus.ACTIVE.value,
            )
        )
        or 0
    )
