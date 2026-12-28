"""User-provided connector sessions (cookies), stored encrypted in `connector_sessions`.

Cookies are encrypted with Fernet (AES-128-CBC + HMAC-SHA256). The key is derived from
`MPS_AUTH_SECRET_KEY` with HKDF, so changing that secret makes stored sessions unreadable
(they must then be set again). Cookie values are never returned by the API or logged.
"""

import base64
import json
from datetime import UTC, datetime
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, select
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


async def save_session(
    session: AsyncSession, connector_id: str, data: dict[str, Any], expires_at: datetime | None
) -> ConnectorSession:
    """Replace the stored session of a connector."""
    await session.execute(
        delete(ConnectorSession).where(ConnectorSession.connector_id == connector_id)
    )
    cookies = data.get("cookies") or []
    row = ConnectorSession(
        connector_id=connector_id,
        session_metadata={
            "v": 1,
            "ciphertext": encrypt(data),
            "cookie_names": sorted({c["name"] for c in cookies}),
            "cookie_count": len(cookies),
        },
        expires_at=expires_at,
    )
    session.add(row)
    await session.flush()
    return row


async def get_session_row(session: AsyncSession, connector_id: str) -> ConnectorSession | None:
    return await session.scalar(
        select(ConnectorSession)
        .where(ConnectorSession.connector_id == connector_id)
        .order_by(ConnectorSession.updated_at.desc())
        .limit(1)
    )


async def load_session(session: AsyncSession, connector_id: str) -> dict[str, Any] | None:
    """Decrypted session data, or None when absent, expired or unreadable."""
    row = await get_session_row(session, connector_id)
    if row is None:
        return None
    if row.expires_at is not None and row.expires_at <= datetime.now(UTC):
        log.info("connector_session_expired", connector_id=connector_id)
        return None
    token = (row.session_metadata or {}).get("ciphertext")
    data = decrypt(token) if isinstance(token, str) else None
    if data is None:
        log.warning("connector_session_unreadable", connector_id=connector_id)
    return data


async def delete_session(session: AsyncSession, connector_id: str) -> int:
    result = await session.execute(
        delete(ConnectorSession).where(ConnectorSession.connector_id == connector_id)
    )
    return int(getattr(result, "rowcount", 0) or 0)
