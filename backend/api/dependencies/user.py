"""Current user, from the session cookie (web) or an `Authorization: Bearer` header (Android)."""

from typing import Annotated

from fastapi import Depends, Request

from api.dependencies.db import SessionDep
from core.config import get_settings
from core.errors import Unauthorized
from core.models import User
from core.security import decode_access_token


def token_from_request(request: Request) -> str | None:
    header = request.headers.get("Authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme.lower() == "bearer" and value:
        return value.strip()
    return request.cookies.get(get_settings().auth_cookie_name)


async def get_current_user(request: Request, session: SessionDep) -> User:
    token = token_from_request(request)
    user_id = decode_access_token(token) if token else None
    if user_id is None:
        raise Unauthorized("Authentication required")
    user = await session.get(User, user_id)
    if user is None or not user.is_active:
        raise Unauthorized("Authentication required")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
