import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status
from sqlalchemy import Select, func, select

from api.dependencies.db import SessionDep
from api.dependencies.pagination import PaginationDep
from api.dependencies.user import CurrentUser
from api.schemas.common import Page
from api.schemas.listings import (
    ListingDetailOut,
    ListingMatchOut,
    ListingOut,
    PricePointOut,
    WatchOut,
)
from connectors.base.models import Seller
from core.errors import NotFound, ValidationFailed
from core.models import Listing, ListingMatch, ListingPrice, SearchProfile
from modules.watchlists import service as watchlists

router = APIRouter(prefix="/listings", tags=["listings"])


def listing_out_fields(
    listing: Listing, matches: list[ListingMatch], *, watched: bool = False
) -> dict[str, object]:
    loc = listing.location_json or {}
    return {
        "id": listing.id,
        "marketplace": listing.marketplace_id,
        "external_id": listing.external_listing_id,
        "title": listing.title,
        "description": listing.description,
        "price": listing.price,
        "currency": listing.currency,
        "condition": listing.condition,
        "location": loc.get("text"),
        "url": listing.canonical_url,
        "image_url": listing.images[0].url if listing.images else None,
        "seller": Seller.model_validate(listing.seller_json or {}),
        "source_created_at": listing.source_created_at,
        "first_seen_at": listing.first_seen_at,
        "last_seen_at": listing.last_seen_at,
        "best_deal_score": max((m.deal_score for m in matches), default=None),
        "watched": watched,
        "matches": [
            ListingMatchOut(
                search_id=m.search_profile_id,
                deal_score=m.deal_score,
                score_breakdown=m.score_breakdown,
                score_details=m.score_details or {},
                first_matched_at=m.first_matched_at,
                last_matched_at=m.last_matched_at,
            )
            for m in matches
        ],
    }


def user_matches(user_id: uuid.UUID) -> Select[ListingMatch]:
    return (
        select(ListingMatch)
        .join(SearchProfile, SearchProfile.id == ListingMatch.search_profile_id)
        .where(SearchProfile.user_id == user_id)
    )


@router.get("", response_model=Page[ListingOut])
async def listing_feed(
    session: SessionDep,
    user: CurrentUser,
    paging: PaginationDep,
    search_id: uuid.UUID | None = None,
    marketplace: str | None = None,
    sort: Literal["newest", "deal_score"] = "newest",
) -> Page[ListingOut]:
    """Matched listings of the user's searches. Each listing appears once."""
    agg = (
        select(
            ListingMatch.listing_id.label("listing_id"),
            func.max(ListingMatch.first_matched_at).label("matched_at"),
            func.max(ListingMatch.deal_score).label("score"),
        )
        .join(SearchProfile, SearchProfile.id == ListingMatch.search_profile_id)
        .where(SearchProfile.user_id == user.id)
        .group_by(ListingMatch.listing_id)
    )
    if search_id is not None:
        agg = agg.where(ListingMatch.search_profile_id == search_id)
    agg_sq = agg.subquery()
    query = select(Listing).join(agg_sq, agg_sq.c.listing_id == Listing.id)
    if marketplace:
        query = query.where(Listing.marketplace_id == marketplace)
    total = await session.scalar(select(func.count()).select_from(query.subquery())) or 0
    order = (
        (agg_sq.c.score.desc(), agg_sq.c.matched_at.desc())
        if sort == "deal_score"
        else (agg_sq.c.matched_at.desc(), Listing.id)
    )
    listings = (
        await session.scalars(query.order_by(*order).offset(paging.offset).limit(paging.page_size))
    ).all()
    ids = [x.id for x in listings]
    match_rows = (
        (await session.scalars(user_matches(user.id).where(ListingMatch.listing_id.in_(ids)))).all()
        if ids
        else []
    )
    by_listing: dict[uuid.UUID, list[ListingMatch]] = {}
    for m in match_rows:
        if search_id is None or m.search_profile_id == search_id:
            by_listing.setdefault(m.listing_id, []).append(m)
    watched = await watchlists.watched_ids(session, user.id, ids)
    return Page(
        items=[
            ListingOut(**listing_out_fields(x, by_listing.get(x.id, []), watched=x.id in watched))
            for x in listings
        ],
        page=paging.page,
        page_size=paging.page_size,
        total=total,
    )


async def _get_listing(session: SessionDep, listing_id: uuid.UUID) -> Listing:
    listing = await session.get(Listing, listing_id)
    if listing is None:
        raise NotFound("Listing not found")
    return listing


@router.get("/compare", response_model=list[ListingDetailOut])
async def compare_listings(
    session: SessionDep,
    user: CurrentUser,
    ids: Annotated[list[uuid.UUID], Query(description="2-4 listing IDs")],
) -> list[ListingDetailOut]:
    """Listing comparison (Phase 5): details and price history of 2-4 listings, in order."""
    unique = list(dict.fromkeys(ids))
    if not 2 <= len(unique) <= 4:
        raise ValidationFailed("Select between 2 and 4 different listings to compare")
    return [await _detail(session, user, listing_id) for listing_id in unique]


@router.get("/{listing_id}", response_model=ListingDetailOut)
async def get_listing(
    listing_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> ListingDetailOut:
    return await _detail(session, user, listing_id)


async def _detail(
    session: SessionDep, user: CurrentUser, listing_id: uuid.UUID
) -> ListingDetailOut:
    listing = await _get_listing(session, listing_id)
    matches = list(
        (
            await session.scalars(
                user_matches(user.id).where(ListingMatch.listing_id == listing_id)
            )
        ).all()
    )
    prices = (
        await session.scalars(
            select(ListingPrice)
            .where(ListingPrice.listing_id == listing_id)
            .order_by(ListingPrice.observed_at)
        )
    ).all()
    watched = bool(await watchlists.watched_ids(session, user.id, [listing_id]))
    return ListingDetailOut(
        **listing_out_fields(listing, matches, watched=watched),
        images=[i.url for i in listing.images],
        price_history=[
            PricePointOut(price=p.price, currency=p.currency, observed_at=p.observed_at)
            for p in prices
        ],
    )


@router.post("/{listing_id}/watch", response_model=WatchOut)
async def watch_listing(
    listing_id: uuid.UUID, session: SessionDep, user: CurrentUser, response: Response
) -> WatchOut:
    await _get_listing(session, listing_id)
    entry, created = await watchlists.watch(session, user.id, listing_id)
    await session.commit()
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return WatchOut(id=entry.id, listing_id=entry.listing_id, created_at=entry.created_at)


@router.delete("/{listing_id}/watch", status_code=status.HTTP_204_NO_CONTENT)
async def unwatch_listing(
    listing_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> Response:
    await _get_listing(session, listing_id)
    await watchlists.unwatch(session, user.id, listing_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
