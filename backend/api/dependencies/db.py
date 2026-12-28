from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from core.database import get_sessionmaker
from core.queue import get_valkey


async def get_session() -> AsyncIterator[AsyncSession]:
    """Request-scoped session. Routes that write call `commit()` before returning."""
    async with get_sessionmaker()() as session:
        try:
            yield session
        finally:
            await session.rollback()


def valkey_client() -> Valkey:
    return get_valkey()


SessionDep = Annotated[AsyncSession, Depends(get_session)]
ValkeyDep = Annotated[Valkey, Depends(valkey_client)]
