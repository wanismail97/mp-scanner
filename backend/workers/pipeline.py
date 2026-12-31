"""Listing pipeline: normalize -> deduplicate -> price tracking -> match -> notify.

Each listing is processed in its own short transaction, guarded by advisory locks on its
identity keys, so concurrent workers cannot create duplicate listings and a crash part way
through a batch leaves every processed listing consistent. Re-processing is idempotent.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from connectors.base.connector import BaseConnector
from connectors.base.exceptions import ConnectorError
from connectors.base.models import NormalizedListing
from core.database import db_now, session_scope
from core.enums import NotificationEventType
from core.logging import get_logger
from core.models import ListingMatch, ScanError, SearchProfile, Watchlist
from modules.listings.dedup import UpsertResult, upsert_listing
from modules.listings.normalizer import PreparedListing, prepare_listing
from modules.matching.engine import MatchProfile, MatchResult, evaluate
from modules.notifications.events import NotificationEvent
from modules.notifications.service import emit

log = get_logger(__name__)


@dataclass
class PipelineStats:
    listings_found: int = 0
    stored_new: int = 0
    matched: int = 0
    new_matches: int = 0
    events: int = 0
    invalid: int = 0
    errors: list[str] = field(default_factory=list)


def identity_lock_keys(prepared: PreparedListing) -> list[str]:
    item = prepared.listing
    keys = [f"{item.marketplace}|fp|{prepared.fingerprint}"]
    if item.external_id:
        keys.append(f"{item.marketplace}|ext|{item.external_id}")
    if prepared.canonical_url:
        keys.append(f"{item.marketplace}|url|{prepared.canonical_url}")
    return sorted(keys)


async def _lock_identity(session: AsyncSession, prepared: PreparedListing) -> None:
    for k in identity_lock_keys(prepared):
        await session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(k, 0))))


async def _apply_match(
    session: AsyncSession,
    *,
    profile: SearchProfile,
    upsert: UpsertResult,
    result: MatchResult,
    prepared: PreparedListing,
    scan_run_id: uuid.UUID,
) -> tuple[bool, int]:
    """Record the match and emit events. Returns (is_new_match, events_emitted)."""
    listing = upsert.listing
    now = await db_now(session)
    inserted = (
        await session.execute(
            insert(ListingMatch)
            .values(
                id=uuid.uuid4(),
                listing_id=listing.id,
                search_profile_id=profile.id,
                scan_run_id=scan_run_id,
                deal_score=result.score,
                score_breakdown=result.breakdown,
                score_details=result.details,
                last_price=listing.price,
                last_content_hash=listing.content_hash,
                first_matched_at=now,
                last_matched_at=now,
            )
            .on_conflict_do_nothing(index_elements=["listing_id", "search_profile_id"])
            .returning(ListingMatch.id)
        )
    ).scalar_one_or_none()

    base: dict[str, Any] = {
        "user_id": profile.user_id,
        "search_profile_id": profile.id,
        "listing_id": listing.id,
        "scan_run_id": scan_run_id,
    }
    price_txt = f"{listing.currency} {listing.price}" if listing.price is not None else "-"
    payload = {
        "listing_id": str(listing.id),
        "marketplace": listing.marketplace_id,
        "title": listing.title,
        "price": str(listing.price) if listing.price is not None else None,
        "currency": listing.currency,
        "url": listing.canonical_url,
        "deal_score": result.score,
    }

    if inserted is not None:
        stored = await emit(
            session,
            NotificationEvent(
                **base,
                event_type=NotificationEventType.NEW_LISTING,
                change="match",
                title=f"New listing: {listing.title}",
                body=f"{price_txt} · {profile.name} · score {result.score}",
                payload=payload,
            ),
            profile=profile,
        )
        return True, int(stored)

    match = (
        await session.scalars(
            select(ListingMatch)
            .where(
                ListingMatch.listing_id == listing.id,
                ListingMatch.search_profile_id == profile.id,
            )
            .with_for_update()
        )
    ).one()
    events = 0
    if (
        listing.price is not None
        and match.last_price is not None
        and listing.price < match.last_price
    ):
        events += await emit(
            session,
            NotificationEvent(
                **base,
                event_type=NotificationEventType.PRICE_DROP,
                change=f"{match.last_price}->{listing.price}@{now.isoformat()}",
                title=f"Price drop: {listing.title}",
                body=f"{listing.currency} {match.last_price} → {price_txt} · {profile.name}",
                payload={**payload, "previous_price": str(match.last_price)},
            ),
            profile=profile,
        )
    elif match.last_content_hash is not None and match.last_content_hash != listing.content_hash:
        events += await emit(
            session,
            NotificationEvent(
                **base,
                event_type=NotificationEventType.LISTING_UPDATED,
                change=listing.content_hash,
                title=f"Listing updated: {listing.title}",
                body=f"{price_txt} · {profile.name}",
                payload=payload,
            ),
            profile=profile,
        )
    match.last_price = listing.price
    match.last_content_hash = listing.content_hash
    match.deal_score = result.score
    match.score_breakdown = result.breakdown
    match.score_details = result.details
    match.last_matched_at = now
    match.scan_run_id = scan_run_id
    return False, events


async def process_one(
    *,
    normalized: NormalizedListing,
    profile_id: uuid.UUID,
    match_profile: MatchProfile,
    scan_run_id: uuid.UUID,
    stats: PipelineStats,
) -> None:
    prepared = prepare_listing(normalized)
    async with session_scope() as session:
        await _lock_identity(session, prepared)
        now = await db_now(session)
        upsert = await upsert_listing(session, prepared, now=now, scan_run_id=scan_run_id)
        stats.stored_new += int(upsert.is_new)
        result = evaluate(
            match_profile, prepared.listing, first_seen_at=upsert.listing.first_seen_at, now=now
        )
        profile = await session.get_one(SearchProfile, profile_id)
        if upsert.price_dropped:
            # The profile's own price-drop event covers its owner when the listing matches.
            skip_user = profile.user_id if result.matched else None
            stats.events += await _watchlist_price_drops(session, upsert, now, skip_user)
        if not result.matched:
            return
        stats.matched += 1
        is_new, events = await _apply_match(
            session,
            profile=profile,
            upsert=upsert,
            result=result,
            prepared=prepared,
            scan_run_id=scan_run_id,
        )
        stats.new_matches += int(is_new)
        stats.events += events


async def _watchlist_price_drops(
    session: AsyncSession,
    upsert: UpsertResult,
    now: datetime,
    skip_user: uuid.UUID | None,
) -> int:
    """Price-drop alerts for users watching the listing (Phase 5), whatever their searches."""
    listing = upsert.listing
    users = (
        await session.scalars(select(Watchlist.user_id).where(Watchlist.listing_id == listing.id))
    ).all()
    events = 0
    for user_id in users:
        if user_id == skip_user:
            continue
        events += await emit(
            session,
            NotificationEvent(
                user_id=user_id,
                search_profile_id=None,
                listing_id=listing.id,
                scan_run_id=None,
                event_type=NotificationEventType.PRICE_DROP,
                change=f"watch:{upsert.previous_price}->{listing.price}@{now.isoformat()}",
                title=f"Price drop: {listing.title}",
                body=f"{listing.currency} {upsert.previous_price} → {listing.currency} "
                f"{listing.price} · Watchlist",
                payload={
                    "listing_id": str(listing.id),
                    "marketplace": listing.marketplace_id,
                    "title": listing.title,
                    "price": str(listing.price),
                    "previous_price": str(upsert.previous_price),
                    "currency": listing.currency,
                    "url": listing.canonical_url,
                    "source": "watchlist",
                },
            ),
        )
    return events


async def normalize_raw(connector: BaseConnector, raw: dict[str, Any]) -> NormalizedListing:
    normalized = await connector.normalize(raw)
    if normalized.marketplace != connector.metadata.marketplace_id:
        raise ConnectorError(
            f"Connector {connector.metadata.id} produced marketplace '{normalized.marketplace}'"
        )
    return normalized


async def record_invalid(
    scan_run_id: uuid.UUID, connector_id: str, attempt: int, exc: Exception, raw: dict[str, Any]
) -> None:
    async with session_scope() as session:
        session.add(
            ScanError(
                scan_run_id=scan_run_id,
                connector_id=connector_id,
                attempt=attempt,
                error_type="InvalidListing",
                message=str(exc)[:2000],
                details={"raw_keys": sorted(raw)[:50]},
                retryable=False,
            )
        )


INVALID_LISTING_ERRORS = (ValidationError, ConnectorError, KeyError, ValueError, TypeError)
