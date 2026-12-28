"""Scan scheduler (blueprint section 6).

Runs as its own service. All time maths uses the database clock. Each tick:

1. Promote due delayed retries onto worker queues.
2. Recover work lost to crashes/restarts (stale running or never-dispatched jobs).
3. Expire schedules whose monitoring duration has ended.
4. Create one scan run per due slot (unique idempotency key) and dispatch its jobs.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from connectors.registry import available_connectors
from core.config import Settings, get_settings
from core.database import db_now, session_scope
from core.enums import (
    ConnectorRunStatus,
    NotificationEventType,
    ScanRunStatus,
    ScheduleStatus,
    SearchStatus,
    queue_for_strategy,
)
from core.logging import get_logger
from core.models import (
    Connector,
    Marketplace,
    ScanRun,
    ScanRunConnector,
    ScanSchedule,
    SearchProfile,
)
from modules.notifications.events import NotificationEvent
from modules.notifications.service import emit
from modules.scheduler.finalize import finalize_run
from workers.jobs import ScanJob
from workers.router import enqueue, promote_due

log = get_logger(__name__)


@dataclass
class TickStats:
    promoted: int = 0
    runs_created: int = 0
    slots_skipped: int = 0
    expired: int = 0
    recovered: int = 0
    redispatched: int = 0
    jobs: list[ScanJob] = field(default_factory=list)


def current_slot(next_run_at: datetime, interval_seconds: int, now: datetime) -> datetime:
    """Latest slot <= now on the grid next_run_at + k*interval. Missed slots (e.g. while
    the scheduler was down) collapse into a single catch-up run."""
    if now <= next_run_at:
        return next_run_at
    missed = int((now - next_run_at).total_seconds() // interval_seconds)
    return next_run_at + timedelta(seconds=missed * interval_seconds)


def idempotency_key(schedule_id: uuid.UUID, slot: datetime) -> str:
    return f"{schedule_id}:{slot.astimezone(UTC).isoformat()}"


async def _expire(session: AsyncSession, sched: ScanSchedule, profile: SearchProfile) -> None:
    sched.status = ScheduleStatus.EXPIRED.value
    sched.next_run_at = None
    profile.status = SearchStatus.EXPIRED.value
    await emit(
        session,
        NotificationEvent(
            user_id=profile.user_id,
            event_type=NotificationEventType.SEARCH_EXPIRED,
            change=f"{sched.id}:{sched.starts_at.isoformat() if sched.starts_at else ''}",
            title=f"Scan '{profile.name}' has ended",
            body="The monitoring duration for this search has finished.",
            search_profile_id=profile.id,
            payload={"schedule_id": str(sched.id)},
        ),
        profile=profile,
    )
    log.info("schedule_expired", schedule_id=str(sched.id), search_profile_id=str(profile.id))


async def _enabled_connectors(session: AsyncSession, profile: SearchProfile) -> list[Connector]:
    marketplace_ids = [m.marketplace_id for m in profile.marketplaces]
    if not marketplace_ids:
        return []
    available = set(available_connectors())
    rows = (
        await session.scalars(
            select(Connector)
            .join(Marketplace, Marketplace.id == Connector.marketplace_id)
            .where(
                Connector.marketplace_id.in_(marketplace_ids),
                Connector.enabled.is_(True),
                Marketplace.enabled.is_(True),
            )
        )
    ).all()
    return [c for c in rows if c.id in available]


async def _create_run(
    session: AsyncSession,
    sched: ScanSchedule,
    profile: SearchProfile,
    slot: datetime,
    now: datetime,
    stats: TickStats,
) -> None:
    run_id = uuid.uuid4()
    inserted = (
        await session.execute(
            insert(ScanRun)
            .values(
                id=run_id,
                scan_schedule_id=sched.id,
                search_profile_id=profile.id,
                slot_at=slot,
                idempotency_key=idempotency_key(sched.id, slot),
                status=ScanRunStatus.QUEUED.value,
                queued_at=now,
            )
            .on_conflict_do_nothing(index_elements=[ScanRun.idempotency_key])
            .returning(ScanRun.id)
        )
    ).scalar_one_or_none()
    if inserted is None:
        stats.slots_skipped += 1
        return

    connectors = await _enabled_connectors(session, profile)
    if not connectors:
        run = await session.get_one(ScanRun, run_id)
        run.status = ScanRunStatus.FAILED.value
        run.finished_at = now
        run.error = "No enabled connector for the selected marketplaces"
        stats.runs_created += 1
        log.warning("scan_run_no_connectors", scan_run_id=str(run_id))
        return

    for c in connectors:
        src_id = uuid.uuid4()
        session.add(
            ScanRunConnector(
                id=src_id,
                scan_run_id=run_id,
                connector_id=c.id,
                status=ConnectorRunStatus.QUEUED.value,
                enqueued_at=now,
            )
        )
        stats.jobs.append(
            ScanJob(
                scan_run_connector_id=src_id,
                scan_run_id=run_id,
                connector_id=c.id,
                queue=queue_for_strategy(c.execution_strategy),
            )
        )
    stats.runs_created += 1
    log.info(
        "scan_run_created",
        scan_run_id=str(run_id),
        schedule_id=str(sched.id),
        slot_at=slot.isoformat(),
        connectors=[c.id for c in connectors],
    )


async def schedule_due(session: AsyncSession, settings: Settings, stats: TickStats) -> None:
    now = await db_now(session)
    due = (
        await session.scalars(
            select(ScanSchedule)
            .where(ScanSchedule.status == ScheduleStatus.ACTIVE.value)
            .where(ScanSchedule.next_run_at <= now)
            .order_by(ScanSchedule.next_run_at)
            .limit(settings.scheduler_batch_size)
            .with_for_update(skip_locked=True)
        )
    ).all()
    for sched in due:
        profile = await session.get_one(SearchProfile, sched.search_profile_id)
        if sched.ends_at is not None and now >= sched.ends_at:
            await _expire(session, sched, profile)
            stats.expired += 1
            continue
        assert sched.next_run_at is not None
        slot = current_slot(sched.next_run_at, sched.interval_seconds, now)
        in_flight = await session.scalar(
            select(ScanRun.id)
            .where(ScanRun.scan_schedule_id == sched.id)
            .where(ScanRun.status.in_((ScanRunStatus.QUEUED.value, ScanRunStatus.RUNNING.value)))
            .limit(1)
        )
        if in_flight is not None:
            # Never overlap runs of the same search; this slot is skipped.
            stats.slots_skipped += 1
            log.info("slot_skipped_previous_run_active", schedule_id=str(sched.id))
        else:
            await _create_run(session, sched, profile, slot, now, stats)
            sched.last_run_at = slot
        nxt = slot + timedelta(seconds=sched.interval_seconds)
        sched.next_run_at = min(nxt, sched.ends_at) if sched.ends_at else nxt


async def recover(session: AsyncSession, settings: Settings, stats: TickStats) -> None:
    """Re-dispatch jobs whose queue entry or worker was lost (e.g. after a restart)."""
    now = await db_now(session)
    grace = timedelta(seconds=settings.running_grace_seconds)
    stale_running = (
        await session.scalars(
            select(ScanRunConnector)
            .where(ScanRunConnector.status == ConnectorRunStatus.RUNNING.value)
            .where(ScanRunConnector.deadline_at < now - grace)
            .with_for_update(skip_locked=True)
        )
    ).all()
    for src in stale_running:
        connector = await session.get(Connector, src.connector_id)
        max_attempts = connector.max_attempts if connector else settings.default_max_attempts
        run = await session.get_one(ScanRun, src.scan_run_id)
        profile = await session.get_one(SearchProfile, run.search_profile_id)
        if src.attempt >= max_attempts:
            src.status = ConnectorRunStatus.FAILED.value
            src.finished_at = now
            src.error = "Worker did not finish before the job deadline"
            await finalize_run(session, run.id, now)
            log.warning("job_abandoned", scan_run_connector_id=str(src.id))
            continue
        src.status = ConnectorRunStatus.QUEUED.value
        src.enqueued_at = now
        src.error = "Recovered after worker interruption"
        stats.recovered += 1
        stats.jobs.append(_job_for(src, connector))
        await emit(
            session,
            NotificationEvent(
                user_id=profile.user_id,
                event_type=NotificationEventType.SCAN_RECOVERY,
                change=f"{src.id}:{src.attempt}",
                title=f"Scan '{profile.name}' recovered",
                body=f"Connector {src.connector_id} was interrupted and has been re-queued.",
                search_profile_id=profile.id,
                scan_run_id=run.id,
                payload={"connector_id": src.connector_id, "attempt": src.attempt},
            ),
            profile=profile,
        )
        log.warning("job_recovered", scan_run_connector_id=str(src.id), attempt=src.attempt)

    stale_queued = (
        await session.scalars(
            select(ScanRunConnector)
            .where(ScanRunConnector.status == ConnectorRunStatus.QUEUED.value)
            .where(
                or_(
                    ScanRunConnector.enqueued_at.is_(None),
                    ScanRunConnector.enqueued_at
                    < now - timedelta(seconds=settings.stale_queued_seconds),
                )
            )
            .with_for_update(skip_locked=True)
        )
    ).all()
    for src in stale_queued:
        connector = await session.get(Connector, src.connector_id)
        src.enqueued_at = now
        stats.redispatched += 1
        stats.jobs.append(_job_for(src, connector))


def _job_for(src: ScanRunConnector, connector: Connector | None) -> ScanJob:
    strategy = connector.execution_strategy if connector else "http"
    return ScanJob(
        scan_run_connector_id=src.id,
        scan_run_id=src.scan_run_id,
        connector_id=src.connector_id,
        queue=queue_for_strategy(strategy),
    )


async def tick(valkey: Valkey, settings: Settings | None = None) -> TickStats:
    settings = settings or get_settings()
    stats = TickStats()
    stats.promoted = await promote_due(valkey)
    async with session_scope() as session:
        await recover(session, settings, stats)
        await schedule_due(session, settings, stats)
    # Dispatch only after the rows are committed. If this fails, `recover` re-dispatches.
    await enqueue(valkey, stats.jobs)
    return stats
