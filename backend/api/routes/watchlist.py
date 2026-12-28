import uuid

from fastapi import APIRouter
from sqlalchemy import func, select

from api.dependencies.db import SessionDep
from api.dependencies.pagination import PaginationDep
from api.dependencies.user import CurrentUser
from api.routes.listings import listing_out_fields, user_matches
from api.schemas.common import Page
from api.schemas.listings import ListingOut, WatchlistItemOut
from core.models import Listing, ListingMatch, Watchlist

router = APIRouter(prefix="/watchlist", tags=["watchlist"])


@router.get("", response_model=Page[WatchlistItemOut])
async def list_watchlist(
    session: SessionDep, user: CurrentUser, paging: PaginationDep
) -> Page[WatchlistItemOut]:
    base = select(Watchlist).where(Watchlist.user_id == user.id)
    total = await session.scalar(select(func.count()).select_from(base.subquery())) or 0
    entries = (
        await session.scalars(
            base.order_by(Watchlist.created_at.desc()).offset(paging.offset).limit(paging.page_size)
        )
    ).all()
    ids = [e.listing_id for e in entries]
    listings = (
        {x.id: x for x in (await session.scalars(select(Listing).where(Listing.id.in_(ids)))).all()}
        if ids
        else {}
    )
    matches: dict[uuid.UUID, list[ListingMatch]] = {}
    if ids:
        for m in (
            await session.scalars(user_matches(user.id).where(ListingMatch.listing_id.in_(ids)))
        ).all():
            matches.setdefault(m.listing_id, []).append(m)
    items = [
        WatchlistItemOut(
            id=e.id,
            created_at=e.created_at,
            listing=ListingOut(
                **listing_out_fields(
                    listings[e.listing_id], matches.get(e.listing_id, []), watched=True
                )
            ),
        )
        for e in entries
        if e.listing_id in listings
    ]
    return Page(items=items, page=paging.page, page_size=paging.page_size, total=total)
