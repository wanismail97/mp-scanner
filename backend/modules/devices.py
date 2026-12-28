"""Push devices (blueprint 7.1 `devices`): one row per push token."""

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Device


async def register(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    platform: str,
    push_token: str,
    name: str | None,
) -> tuple[Device, bool]:
    """Upsert by push token. A token re-registered after another sign-in moves to this user."""
    existed = await session.scalar(select(Device.id).where(Device.push_token == push_token))
    values = insert(Device).values(
        id=uuid.uuid4(),
        user_id=user_id,
        platform=platform,
        push_token=push_token,
        name=name,
        last_seen_at=func.now(),
    )
    stmt = values.on_conflict_do_update(
        index_elements=[Device.push_token],
        set_={
            "user_id": values.excluded.user_id,
            "platform": values.excluded.platform,
            "name": values.excluded.name,
            "last_seen_at": func.now(),
        },
    ).returning(Device.id)
    device_id = (await session.execute(stmt)).scalar_one()
    device = await session.get(Device, device_id, populate_existing=True)
    assert device is not None
    return device, existed is None


async def unregister(session: AsyncSession, user_id: uuid.UUID, device_id: uuid.UUID) -> bool:
    result = await session.execute(
        delete(Device).where(Device.id == device_id, Device.user_id == user_id)
    )
    return bool(getattr(result, "rowcount", 0))
