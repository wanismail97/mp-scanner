"""Duplicate detection and listing upsert (blueprint 7.4, 7.5 and 8.3).

Identity priority: (marketplace, external ID) -> canonical URL -> fingerprint.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Listing, ListingImage, ListingPrice
from modules.listings.normalizer import PreparedListing


@dataclass(frozen=True)
class UpsertResult:
    listing: Listing
    is_new: bool
    previous_price: Decimal | None
    price_changed: bool
    content_changed: bool
    matched_by: str  # "new" | "external_id" | "canonical_url" | "fingerprint"

    @property
    def price_dropped(self) -> bool:
        return (
            self.price_changed
            and self.previous_price is not None
            and self.listing.price is not None
            and self.listing.price < self.previous_price
        )


async def find_existing(
    session: AsyncSession, prepared: PreparedListing
) -> tuple[Listing | None, str]:
    item = prepared.listing
    if item.external_id:
        found = await session.scalar(
            select(Listing)
            .where(Listing.marketplace_id == item.marketplace)
            .where(Listing.external_listing_id == item.external_id)
            .with_for_update()
        )
        if found is not None:
            return found, "external_id"
    if prepared.canonical_url:
        found = await session.scalar(
            select(Listing)
            .where(Listing.marketplace_id == item.marketplace)
            .where(Listing.canonical_url == prepared.canonical_url)
            .order_by(Listing.first_seen_at)
            .limit(1)
            .with_for_update()
        )
        if found is not None:
            return found, "canonical_url"
    found = await session.scalar(
        select(Listing)
        .where(Listing.marketplace_id == item.marketplace)
        .where(Listing.fingerprint == prepared.fingerprint)
        .order_by(Listing.first_seen_at)
        .limit(1)
        .with_for_update()
    )
    if found is not None:
        return found, "fingerprint"
    return None, "new"


async def _record_price(
    session: AsyncSession,
    listing: Listing,
    now: datetime,
    scan_run_id: uuid.UUID | None,
) -> None:
    if listing.price is None:
        return
    session.add(
        ListingPrice(
            listing_id=listing.id,
            price=listing.price,
            currency=listing.currency,
            observed_at=now,
            scan_run_id=scan_run_id,
        )
    )


async def _ensure_image(session: AsyncSession, listing: Listing, url: str | None) -> None:
    if not url:
        return
    exists = await session.scalar(
        select(ListingImage.id).where(
            ListingImage.listing_id == listing.id, ListingImage.url == url
        )
    )
    if exists is None:
        session.add(ListingImage(listing_id=listing.id, url=url, position=0))


async def upsert_listing(
    session: AsyncSession,
    prepared: PreparedListing,
    *,
    now: datetime,
    scan_run_id: uuid.UUID | None = None,
) -> UpsertResult:
    item = prepared.listing
    existing, matched_by = await find_existing(session, prepared)

    if existing is None:
        listing = Listing(
            id=uuid.uuid4(),
            marketplace_id=item.marketplace,
            external_listing_id=item.external_id,
            title=item.title,
            description=item.description,
            price=item.price,
            currency=item.currency,
            condition=item.condition,
            location_json=_location_json(prepared),
            canonical_url=prepared.canonical_url,
            seller_json=item.seller.model_dump(),
            fingerprint=prepared.fingerprint,
            content_hash=prepared.content_hash,
            source_created_at=item.source_created_at,
            first_seen_at=now,
            last_seen_at=now,
            raw_metadata=item.raw,
        )
        session.add(listing)
        await session.flush()
        await _record_price(session, listing, now, scan_run_id)
        await _ensure_image(session, listing, item.image_url)
        return UpsertResult(listing, True, None, False, False, "new")

    previous_price = existing.price
    price_changed = item.price is not None and item.price != previous_price
    content_changed = prepared.content_hash != existing.content_hash

    existing.last_seen_at = now
    if price_changed:
        existing.price = item.price
        existing.currency = item.currency
    if content_changed:
        existing.title = item.title
        existing.description = item.description
        existing.condition = item.condition
        existing.location_json = _location_json(prepared)
        existing.content_hash = prepared.content_hash
    if existing.external_listing_id is None and item.external_id:
        existing.external_listing_id = item.external_id
    if existing.canonical_url is None and prepared.canonical_url:
        existing.canonical_url = prepared.canonical_url
    existing.seller_json = item.seller.model_dump()
    existing.raw_metadata = item.raw
    await session.flush()
    if price_changed:
        await _record_price(session, existing, now, scan_run_id)
    await _ensure_image(session, existing, item.image_url)
    return UpsertResult(existing, False, previous_price, price_changed, content_changed, matched_by)


def _location_json(prepared: PreparedListing) -> dict[str, object] | None:
    item = prepared.listing
    if item.location is None and item.coordinates is None:
        return None
    return {
        "text": item.location,
        "coordinates": item.coordinates.model_dump() if item.coordinates else None,
    }
