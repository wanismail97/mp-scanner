"""Current user. Phase 1 has no authentication (Phase 2), so every request acts as the
single configured owner of this personal edition."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from api.dependencies.db import SessionDep
from core.config import get_settings
from core.models import User


async def get_current_user(session: SessionDep) -> User:
    email = get_settings().default_user_email
    user = await session.scalar(select(User).where(User.email == email))
    if user is None:
        await session.execute(
            insert(User).values(email=email, display_name="Owner").on_conflict_do_nothing()
        )
        await session.commit()
        user = await session.scalar(select(User).where(User.email == email))
    assert user is not None
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
