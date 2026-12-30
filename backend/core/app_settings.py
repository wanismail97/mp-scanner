"""System-wide settings edited in the UI, stored in `app_settings` (key -> JSON value)."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from core.models import AppSetting

CONNECTOR_SESSION_LIMIT = "connector_session_limit"
DEFAULT_CONNECTOR_SESSION_LIMIT = 5
MAX_CONNECTOR_SESSION_LIMIT = 20


async def get_setting(session: AsyncSession, key: str, default: Any) -> Any:
    row = await session.get(AppSetting, key)
    return default if row is None else row.value


async def set_setting(session: AsyncSession, key: str, value: Any) -> None:
    row = await session.get(AppSetting, key)
    if row is None:
        session.add(AppSetting(key=key, value=value))
    else:
        row.value = value
    await session.flush()


async def connector_session_limit(session: AsyncSession) -> int:
    """Most cookie sessions one connector may hold."""
    value = await get_setting(session, CONNECTOR_SESSION_LIMIT, DEFAULT_CONNECTOR_SESSION_LIMIT)
    return value if isinstance(value, int) and value >= 1 else DEFAULT_CONNECTOR_SESSION_LIMIT
