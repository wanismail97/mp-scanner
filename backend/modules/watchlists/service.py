"""Watchlist: listings the user has saved."""

import uuid
from collections.abc import Iterable

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Watchlist


async def watch(
    session: AsyncSession, user_id: uuid.UUID, listing_id: uuid.UUID
) -> tuple[Watchlist, bool]:
    """Add a listing to the watchlist. Returns (entry, created)."""
    inserted = (
        await session.execute(
            insert(Watchlist)
            .values(id=uuid.uuid4(), user_id=user_id, listing_id=listing_id)
            .on_conflict_do_nothing(index_elements=["user_id", "listing_id"])
            .returning(Watchlist.id)
        )
    ).scalar_one_or_none()
    entry = await session.scalar(
        select(Watchlist).where(Watchlist.user_id == user_id, Watchlist.listing_id == listing_id)
    )
    assert entry is not None
    return entry, inserted is not None


async def unwatch(session: AsyncSession, user_id: uuid.UUID, listing_id: uuid.UUID) -> bool:
    result = await session.execute(
        delete(Watchlist)
        .where(Watchlist.user_id == user_id, Watchlist.listing_id == listing_id)
        .returning(Watchlist.id)
    )
    return result.scalar_one_or_none() is not None


async def watched_ids(
    session: AsyncSession, user_id: uuid.UUID, listing_ids: Iterable[uuid.UUID]
) -> set[uuid.UUID]:
    ids = list(listing_ids)
    if not ids:
        return set()
    rows = await session.scalars(
        select(Watchlist.listing_id).where(
            Watchlist.user_id == user_id, Watchlist.listing_id.in_(ids)
        )
    )
    return set(rows.all())
