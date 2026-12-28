"""Authentication: login, logout and current user.

Accounts are created with the CLI (`python -m core.cli create-user`); there is no public
sign-up in this personal edition.
"""

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import func, select

from api.dependencies.db import SessionDep, ValkeyDep
from api.dependencies.user import CurrentUser
from api.schemas.auth import LoginIn, LoginOut, UserOut
from core.config import get_settings
from core.errors import TooManyRequests, Unauthorized
from core.logging import get_logger
from core.models import User
from core.queue import key
from core.security import create_access_token, hash_password, needs_rehash, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
log = get_logger(__name__)


def _limit_key(email: str, request: Request) -> str:
    ip = request.client.host if request.client else "unknown"
    return key("login-failures", email, ip)


@router.post("/login", response_model=LoginOut)
async def login(
    body: LoginIn, request: Request, response: Response, session: SessionDep, valkey: ValkeyDep
) -> LoginOut:
    s = get_settings()
    email = body.email.strip().lower()
    limit_key = _limit_key(email, request)
    failures = int(await valkey.get(limit_key) or 0)
    if failures >= s.auth_max_failed_logins:
        raise TooManyRequests("Too many failed login attempts. Try again later.")

    user = await session.scalar(select(User).where(func.lower(User.email) == email))
    ok = verify_password(user.password_hash if user else None, body.password)
    if user is None or not ok or not user.is_active:
        await valkey.incr(limit_key)
        await valkey.expire(limit_key, s.auth_failed_login_window_seconds)
        log.warning("login_failed", email=email)
        raise Unauthorized("Invalid email or password")

    await valkey.delete(limit_key)
    if user.password_hash and needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    user.last_login_at = func.now()
    await session.commit()
    await session.refresh(user)

    token = create_access_token(user.id)
    response.set_cookie(
        s.auth_cookie_name,
        token.token,
        max_age=s.auth_token_ttl_seconds,
        httponly=True,
        secure=s.auth_cookie_secure,
        samesite="lax",
        path="/",
    )
    log.info("login_succeeded", user_id=str(user.id))
    return LoginOut(
        user=UserOut.model_validate(user), access_token=token.token, expires_at=token.expires_at
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout() -> Response:
    s = get_settings()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        s.auth_cookie_name, path="/", httponly=True, secure=s.auth_cookie_secure, samesite="lax"
    )
    return response


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
