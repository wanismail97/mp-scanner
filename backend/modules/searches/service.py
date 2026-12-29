"""Search profile management and scan lifecycle commands (start / pause / resume)."""

import uuid
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from core.database import db_now
from core.enums import (
    ConnectorRunStatus,
    KeywordKind,
    ScanRunStatus,
    ScheduleStatus,
    SearchStatus,
)
from core.errors import NotFound, ValidationFailed
from core.logging import get_logger
from core.models import (
    Marketplace,
    ScanRun,
    ScanRunConnector,
    ScanSchedule,
    SearchKeyword,
    SearchMarketplace,
    SearchProfile,
)
from workers.router import request_cancel

log = get_logger(__name__)

IN_FLIGHT_RUN = (ScanRunStatus.QUEUED.value, ScanRunStatus.RUNNING.value)
IN_FLIGHT_CONNECTOR = (ConnectorRunStatus.QUEUED.value, ConnectorRunStatus.RUNNING.value)


@dataclass
class SearchInput:
    """Validated input for creating or updating a search (fields left as None are unchanged
    on update)."""

    name: str | None = None
    keywords: list[str] | None = None
    required_keywords: list[str] | None = None
    exclude_keywords: list[str] | None = None
    price_min: Decimal | None = None
    price_max: Decimal | None = None
    currency: str | None = None
    locations: list[dict[str, Any]] | None = None
    condition: list[str] | None = None
    marketplaces: list[str] | None = None
    interval_seconds: int | None = None
    duration_seconds: int | None = None
    notifications: list[str] | None = None
    fields_set: frozenset[str] = frozenset()


def _clean_keywords(values: list[str]) -> list[str]:
    return list(dict.fromkeys(v.strip() for v in values if v and v.strip()))


async def _validate_marketplaces(session: AsyncSession, ids: list[str]) -> list[str]:
    ids = list(dict.fromkeys(ids))
    if not ids:
        raise ValidationFailed("At least one marketplace is required")
    found = set(
        (
            await session.scalars(
                select(Marketplace.id).where(Marketplace.id.in_(ids), Marketplace.enabled.is_(True))
            )
        ).all()
    )
    missing = [m for m in ids if m not in found]
    if missing:
        raise ValidationFailed("Unknown or disabled marketplace", details={"marketplaces": missing})
    return ids


def _set_keywords(profile: SearchProfile, kind: KeywordKind, values: list[str]) -> None:
    profile.keywords[:] = [k for k in profile.keywords if k.kind != kind]
    for i, kw in enumerate(_clean_keywords(values)):
        profile.keywords.append(SearchKeyword(keyword=kw, kind=kind.value, position=i))


def _check_profile(profile: SearchProfile) -> None:
    positive = [k for k in profile.keywords if k.kind != KeywordKind.EXCLUDED]
    if not positive:
        raise ValidationFailed("At least one keyword or required keyword is needed")
    if (
        profile.price_min is not None
        and profile.price_max is not None
        and profile.price_min > profile.price_max
    ):
        raise ValidationFailed("price_min must not be greater than price_max")


def schedule_of(profile: SearchProfile) -> ScanSchedule:
    return profile.schedules[-1]


async def create_search(
    session: AsyncSession, user_id: uuid.UUID, data: SearchInput
) -> SearchProfile:
    assert data.name is not None and data.interval_seconds is not None
    marketplaces = await _validate_marketplaces(session, data.marketplaces or [])
    profile = SearchProfile(
        user_id=user_id,
        name=data.name.strip(),
        price_min=data.price_min,
        price_max=data.price_max,
        currency=(data.currency or "MYR").upper(),
        locations_json=list(data.locations or []),
        condition_json=list(data.condition or []),
        notification_json=list(data.notifications or []),
        status=SearchStatus.DRAFT.value,
        keywords=[],
        marketplaces=[SearchMarketplace(marketplace_id=m) for m in marketplaces],
        schedules=[
            ScanSchedule(
                interval_seconds=data.interval_seconds,
                duration_seconds=data.duration_seconds,
                status=ScheduleStatus.DRAFT.value,
            )
        ],
    )
    _set_keywords(profile, KeywordKind.ALTERNATIVE, data.keywords or [])
    _set_keywords(profile, KeywordKind.REQUIRED, data.required_keywords or [])
    _set_keywords(profile, KeywordKind.EXCLUDED, data.exclude_keywords or [])
    _check_profile(profile)
    session.add(profile)
    await session.flush()
    log.info("search_created", search_profile_id=str(profile.id))
    return profile


async def get_search(
    session: AsyncSession, user_id: uuid.UUID, search_id: uuid.UUID
) -> SearchProfile:
    profile = await session.scalar(
        select(SearchProfile).where(SearchProfile.id == search_id, SearchProfile.user_id == user_id)
    )
    if profile is None:
        raise NotFound("Search not found")
    return profile


async def update_search(
    session: AsyncSession, user_id: uuid.UUID, search_id: uuid.UUID, data: SearchInput
) -> SearchProfile:
    profile = await get_search(session, user_id, search_id)
    fs = data.fields_set
    if "name" in fs and data.name is not None:
        profile.name = data.name.strip()
    if "keywords" in fs:
        _set_keywords(profile, KeywordKind.ALTERNATIVE, data.keywords or [])
    if "required_keywords" in fs:
        _set_keywords(profile, KeywordKind.REQUIRED, data.required_keywords or [])
    if "exclude_keywords" in fs:
        _set_keywords(profile, KeywordKind.EXCLUDED, data.exclude_keywords or [])
    if "price_min" in fs:
        profile.price_min = data.price_min
    if "price_max" in fs:
        profile.price_max = data.price_max
    if "currency" in fs and data.currency:
        profile.currency = data.currency.upper()
    if "locations" in fs:
        profile.locations_json = list(data.locations or [])
    if "condition" in fs:
        profile.condition_json = list(data.condition or [])
    if "notifications" in fs:
        profile.notification_json = list(data.notifications or [])
    if "marketplaces" in fs:
        ids = await _validate_marketplaces(session, data.marketplaces or [])
        existing = {m.marketplace_id: m for m in profile.marketplaces}
        profile.marketplaces[:] = [
            existing.get(m) or SearchMarketplace(marketplace_id=m) for m in ids
        ]
    sched = schedule_of(profile)
    if "interval_seconds" in fs and data.interval_seconds is not None:
        sched.interval_seconds = data.interval_seconds
    if "duration_seconds" in fs:
        sched.duration_seconds = data.duration_seconds
        if sched.starts_at is not None and sched.status != ScheduleStatus.EXPIRED:
            sched.ends_at = (
                sched.starts_at + timedelta(seconds=data.duration_seconds)
                if data.duration_seconds
                else None
            )
            if sched.ends_at is not None and sched.next_run_at is not None:
                sched.next_run_at = min(sched.next_run_at, sched.ends_at)
    _check_profile(profile)
    await session.flush()
    return profile


async def _halt_in_flight(
    session: AsyncSession, valkey: Valkey, profile_id: uuid.UUID, reason: str
) -> list[str]:
    """Pause queued/running runs of a profile and signal running workers to stop now."""
    run_ids = list(
        (
            await session.scalars(
                select(ScanRun.id).where(
                    ScanRun.search_profile_id == profile_id, ScanRun.status.in_(IN_FLIGHT_RUN)
                )
            )
        ).all()
    )
    if not run_ids:
        return []
    now = await db_now(session)
    await session.execute(
        update(ScanRunConnector)
        .where(
            ScanRunConnector.scan_run_id.in_(run_ids),
            ScanRunConnector.status.in_(IN_FLIGHT_CONNECTOR),
        )
        .values(status=ConnectorRunStatus.PAUSED.value, finished_at=now, error=reason)
    )
    await session.execute(
        update(ScanRun)
        .where(ScanRun.id.in_(run_ids))
        .values(status=ScanRunStatus.PAUSED.value, finished_at=now, error=reason)
    )
    ids = [str(r) for r in run_ids]
    await request_cancel(valkey, ids)
    return ids


async def start_search(
    session: AsyncSession, user_id: uuid.UUID, search_id: uuid.UUID
) -> SearchProfile:
    profile = await get_search(session, user_id, search_id)
    sched = schedule_of(profile)
    if sched.status == ScheduleStatus.ACTIVE:
        return profile
    if sched.status == ScheduleStatus.PAUSED:
        return await resume_search(session, user_id, search_id)
    now = await db_now(session)
    sched.starts_at = now
    sched.ends_at = (
        now + timedelta(seconds=sched.duration_seconds) if sched.duration_seconds else None
    )
    sched.next_run_at = now
    sched.last_run_at = None
    sched.status = ScheduleStatus.ACTIVE.value
    profile.status = SearchStatus.ACTIVE.value
    await session.flush()
    log.info("search_started", search_profile_id=str(profile.id), ends_at=str(sched.ends_at))
    return profile


async def pause_search(
    session: AsyncSession, valkey: Valkey, user_id: uuid.UUID, search_id: uuid.UUID
) -> SearchProfile:
    profile = await get_search(session, user_id, search_id)
    sched = schedule_of(profile)
    if sched.status != ScheduleStatus.ACTIVE:
        raise ValidationFailed(f"Search is {sched.status}; only active searches can be paused")
    sched.status = ScheduleStatus.PAUSED.value
    profile.status = SearchStatus.PAUSED.value
    halted = await _halt_in_flight(session, valkey, profile.id, "paused by user")
    await session.flush()
    log.info("search_paused", search_profile_id=str(profile.id), halted_runs=halted)
    return profile


async def resume_search(
    session: AsyncSession, user_id: uuid.UUID, search_id: uuid.UUID
) -> SearchProfile:
    profile = await get_search(session, user_id, search_id)
    sched = schedule_of(profile)
    if sched.status != ScheduleStatus.PAUSED:
        raise ValidationFailed(f"Search is {sched.status}; only paused searches can be resumed")
    now = await db_now(session)
    sched.status = ScheduleStatus.ACTIVE.value
    sched.next_run_at = min(now, sched.ends_at) if sched.ends_at else now
    profile.status = SearchStatus.ACTIVE.value
    await session.flush()
    log.info("search_resumed", search_profile_id=str(profile.id))
    return profile


async def delete_search(
    session: AsyncSession, valkey: Valkey, user_id: uuid.UUID, search_id: uuid.UUID
) -> None:
    profile = await get_search(session, user_id, search_id)
    await _halt_in_flight(session, valkey, profile.id, "search deleted")
    await session.delete(profile)
    await session.flush()
    log.info("search_deleted", search_profile_id=str(search_id))
