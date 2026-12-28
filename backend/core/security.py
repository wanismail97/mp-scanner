"""Password hashing (argon2id) and access tokens (JWT, HS256)."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from core.config import get_settings

_hasher = PasswordHasher()
_ALGORITHM = "HS256"
# Verified against when the user does not exist, so timing does not reveal valid emails.
_DUMMY_HASH = _hasher.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


@dataclass(frozen=True)
class AccessToken:
    token: str
    expires_at: datetime


def create_access_token(user_id: uuid.UUID) -> AccessToken:
    s = get_settings()
    now = datetime.now(UTC)
    expires = now + timedelta(seconds=s.auth_token_ttl_seconds)
    payload = {"sub": str(user_id), "iat": now, "exp": expires, "jti": uuid.uuid4().hex}
    return AccessToken(jwt.encode(payload, s.auth_secret_key, algorithm=_ALGORITHM), expires)


def decode_access_token(token: str) -> uuid.UUID | None:
    try:
        payload = jwt.decode(
            token,
            get_settings().auth_secret_key,
            algorithms=[_ALGORITHM],
            options={"require": ["sub", "exp", "iat"]},
        )
        return uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        return None
