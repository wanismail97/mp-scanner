"""Worker engine: takes jobs from a queue, runs the connector and the listing pipeline.

Guarantees:
- A job is processed at most once at a time: it is claimed by moving its DB row from
  `queued` to `running` under a row lock; duplicate queue entries are ignored.
- Every connector call has a timeout.
- Retryable failures are retried with exponential backoff up to the connector's max attempts.
- Per-connector concurrency is enforced across all workers.
- A user pause stops a running job promptly (cancel signal polled during execution).
"""

import asyncio
import contextlib
import dataclasses
import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from connectors.base.connector import BaseConnector
from connectors.base.exceptions import (
    Blocked,
    ConnectorError,
    ConnectorTimeout,
    RateLimited,
    SessionRequired,
)
from connectors.registry import get_connector_class
from connectors.sessions import SessionStatus, mark_session_failed, pick_session
from core.config import Settings, get_settings
from core.database import db_now, session_scope
from core.enums import (
    ConnectorRunStatus,
    HealthStatus,
    NotificationEventType,
    ScanRunStatus,
    ScheduleStatus,
    WorkerQueue,
)
from core.logging import get_logger
from core.models import Connector, ScanError, ScanRun, ScanRunConnector, ScanSchedule, SearchProfile
from modules.matching.market import market_reference
from modules.notifications.events import NotificationEvent
from modules.notifications.service import emit
from modules.scheduler.finalize import finalize_run
from modules.searches.criteria import build_criteria, build_match_profile
from workers import concurrency
from workers.backoff import backoff_delay
from workers.jobs import ScanJob
from workers.pipeline import (
    INVALID_LISTING_ERRORS,
    PipelineStats,
    normalize_raw,
    process_one,
    record_invalid,
)
from workers.router import dequeue, enqueue_delayed, is_cancelled

log = get_logger(__name__)


class ScanCancelled(Exception):
    pass


@dataclass
class ClaimedJob:
    job: ScanJob
    attempt: int
    connector_config: dict[str, object]
    timeout_seconds: int
    max_attempts: int
    profile_id: uuid.UUID
    user_id: uuid.UUID
    profile_name: str
    session_data: dict[str, object] | None = None
    session_id: uuid.UUID | None = None
    session_label: str | None = None


class Worker:
    def __init__(self, valkey: Valkey, queue: WorkerQueue, settings: Settings | None = None):
        self.valkey = valkey
        self.queue = queue
        self.settings = settings or get_settings()
        self.worker_id = f"{queue.value}-{uuid.uuid4().hex[:8]}"
        self._stopping = asyncio.Event()

    def stop(self) -> None:
        self._stopping.set()

    async def run_forever(self) -> None:
        log.info("worker_started", worker_id=self.worker_id, queue=self.queue.value)
        loops = [
            asyncio.create_task(self._consume(i)) for i in range(self.settings.worker_concurrency)
        ]
        await self._stopping.wait()
        log.info("worker_stopping", worker_id=self.worker_id)
        _, pending = await asyncio.wait(loops, timeout=self.settings.worker_shutdown_grace_seconds)
        for t in pending:
            t.cancel()
        await asyncio.gather(*pending, return_exceptions=True)

    async def _consume(self, slot: int) -> None:
        while not self._stopping.is_set():
            try:
                job = await dequeue(self.valkey, self.queue, block_seconds=1)
                if job is not None:
                    await self.process(job)
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("worker_loop_error", worker_id=self.worker_id, slot=slot)
                await asyncio.sleep(1.0)

    # ------------------------------------------------------------------ claim

    async def _claim(self, job: ScanJob) -> ClaimedJob | None:
        async with session_scope() as session:
            src = await session.scalar(
                select(ScanRunConnector)
                .where(ScanRunConnector.id == job.scan_run_connector_id)
                .with_for_update(skip_locked=True)
            )
            if src is None or src.status != ConnectorRunStatus.QUEUED:
                log.info(
                    "job_skipped_not_queued", scan_run_connector_id=str(job.scan_run_connector_id)
                )
                return None
            now = await db_now(session)
            run = await session.get_one(ScanRun, src.scan_run_id)
            schedule = await session.get_one(ScanSchedule, run.scan_schedule_id)
            profile = await session.get_one(SearchProfile, run.search_profile_id)
            if schedule.status != ScheduleStatus.ACTIVE:
                src.status = ConnectorRunStatus.PAUSED.value
                src.finished_at = now
                src.error = f"schedule {schedule.status}"
                await finalize_run(session, run.id, now)
                return None
            connector = await session.get(Connector, src.connector_id)
            if connector is None or not connector.enabled:
                src.status = ConnectorRunStatus.FAILED.value
                src.finished_at = now
                src.error = "connector disabled"
                await finalize_run(session, run.id, now)
                return None
            lease_ok = await concurrency.acquire(
                self.valkey,
                connector.id,
                str(src.id),
                connector.concurrency,
                self.settings.concurrency_lease_seconds,
            )
            if not lease_ok:
                delay = self.settings.concurrency_retry_seconds
                src.enqueued_at = now + timedelta(seconds=delay)
                await enqueue_delayed(self.valkey, job, delay)
                log.info("job_deferred_concurrency", connector_id=connector.id)
                return None
            src.status = ConnectorRunStatus.RUNNING.value
            src.attempt += 1
            src.started_at = now
            src.deadline_at = now + timedelta(seconds=connector.timeout_seconds)
            src.error = None
            if run.status == ScanRunStatus.QUEUED:
                run.status = ScanRunStatus.RUNNING.value
                run.started_at = now
            picked = (
                await pick_session(session, connector.id)
                if (connector.capabilities or {}).get("requires_session")
                else None
            )
            return ClaimedJob(
                job=job,
                attempt=src.attempt,
                connector_config=dict(connector.config or {}),
                timeout_seconds=connector.timeout_seconds,
                max_attempts=connector.max_attempts,
                profile_id=profile.id,
                user_id=profile.user_id,
                profile_name=profile.name,
                session_data=picked.data if picked else None,
                session_id=picked.id if picked else None,
                session_label=picked.label if picked else None,
            )

    # ---------------------------------------------------------------- execute

    async def process(self, job: ScanJob) -> None:
        claimed = await self._claim(job)
        if claimed is None:
            return
        log.info(
            "job_started",
            worker_id=self.worker_id,
            scan_run_id=str(job.scan_run_id),
            connector_id=job.connector_id,
            attempt=claimed.attempt,
            session=claimed.session_label,
        )
        try:
            stats = await self._execute(claimed)
        except ScanCancelled:
            await self._finish_cancelled(claimed)
        except Exception as exc:
            await self._finish_failed(claimed, exc)
        else:
            await self._finish_ok(claimed, stats)
        finally:
            await concurrency.release(self.valkey, job.connector_id, str(job.scan_run_connector_id))

    async def _run_search(
        self, connector: BaseConnector, claimed: ClaimedJob
    ) -> list[dict[str, object]]:
        """Run the connector search with a timeout, cancelling it if the user pauses."""
        async with session_scope() as session:
            profile = await session.get_one(SearchProfile, claimed.profile_id)
            criteria = build_criteria(profile)
        run_id = str(claimed.job.scan_run_id)
        search = asyncio.create_task(connector.search(criteria))
        cancelled = False

        async def watch() -> None:
            nonlocal cancelled
            while not search.done():
                if await is_cancelled(self.valkey, run_id):
                    cancelled = True
                    search.cancel()
                    return
                await asyncio.sleep(self.settings.cancel_poll_seconds)

        watcher = asyncio.create_task(watch())
        try:
            async with asyncio.timeout(claimed.timeout_seconds):
                return await search
        except TimeoutError as exc:
            search.cancel()
            raise ConnectorTimeout(f"Connector search exceeded {claimed.timeout_seconds}s") from exc
        except asyncio.CancelledError:
            if cancelled:
                raise ScanCancelled() from None
            search.cancel()
            raise
        finally:
            watcher.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await watcher
            if not search.done():
                search.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await search

    async def _execute(self, claimed: ClaimedJob) -> PipelineStats:
        job = claimed.job
        cls = get_connector_class(job.connector_id)
        connector = cls(claimed.connector_config, session=claimed.session_data)
        stats = PipelineStats()
        async with session_scope() as session:
            profile = await session.get_one(SearchProfile, claimed.profile_id)
            match_profile = dataclasses.replace(
                build_match_profile(profile),
                market=await market_reference(session, profile.id, profile.currency),
            )
        await connector.initialize()
        try:
            raw_items = await self._run_search(connector, claimed)
            stats.listings_found = len(raw_items)
            for raw in raw_items:
                if await is_cancelled(self.valkey, str(job.scan_run_id)):
                    raise ScanCancelled()
                try:
                    normalized = await normalize_raw(connector, raw)
                except INVALID_LISTING_ERRORS as exc:
                    stats.invalid += 1
                    await record_invalid(
                        job.scan_run_id, job.connector_id, claimed.attempt, exc, raw
                    )
                    continue
                await process_one(
                    normalized=normalized,
                    profile_id=claimed.profile_id,
                    match_profile=match_profile,
                    scan_run_id=job.scan_run_id,
                    stats=stats,
                )
        finally:
            await connector.close()
        return stats

    # ----------------------------------------------------------------- finish

    async def _finish_ok(self, claimed: ClaimedJob, stats: PipelineStats) -> None:
        job = claimed.job
        async with session_scope() as session:
            src = await session.get_one(
                ScanRunConnector, job.scan_run_connector_id, with_for_update=True
            )
            now = await db_now(session)
            if src.status != ConnectorRunStatus.RUNNING:
                return  # paused or recovered meanwhile; leave the newer state in place
            src.status = ConnectorRunStatus.COMPLETED.value
            src.finished_at = now
            src.listings_found = stats.listings_found
            src.new_matches = stats.new_matches
            src.error = f"{stats.invalid} invalid listings skipped" if stats.invalid else None
            await finalize_run(session, job.scan_run_id, now)
        log.info(
            "job_completed",
            scan_run_id=str(job.scan_run_id),
            connector_id=job.connector_id,
            listings_found=stats.listings_found,
            stored_new=stats.stored_new,
            matched=stats.matched,
            new_matches=stats.new_matches,
            events=stats.events,
            invalid=stats.invalid,
        )

    async def _finish_cancelled(self, claimed: ClaimedJob) -> None:
        job = claimed.job
        async with session_scope() as session:
            src = await session.get_one(
                ScanRunConnector, job.scan_run_connector_id, with_for_update=True
            )
            now = await db_now(session)
            if src.status == ConnectorRunStatus.RUNNING:
                src.status = ConnectorRunStatus.PAUSED.value
                src.finished_at = now
                src.error = "cancelled by user"
            await finalize_run(session, job.scan_run_id, now)
        log.info("job_cancelled", scan_run_id=str(job.scan_run_id), connector_id=job.connector_id)

    @staticmethod
    async def _connector_error_event(
        session: AsyncSession, claimed: ClaimedJob, exc: Exception
    ) -> NotificationEvent:
        """The connector_error alert for a failed scan, keyed so it is not repeated every scan.

        A rejected login session is reported once: it is not used again until its cookies are
        replaced. Any other failure is reported once per connector and cause until a scan of that
        connector succeeds; a different cause is reported again.
        """
        job = claimed.job
        error = type(exc).__name__
        if claimed.session_id is not None and isinstance(exc, Blocked | SessionRequired):
            change = f"session:{claimed.session_id}:{job.scan_run_connector_id}"
            body = (
                f"Scan '{claimed.profile_name}': session '{claimed.session_label}' was rejected "
                f"({error}). Paste fresh cookies on the Connectors page."
            )
        else:
            last_ok = await session.scalar(
                select(ScanRunConnector.id)
                .where(
                    ScanRunConnector.connector_id == job.connector_id,
                    ScanRunConnector.status == ConnectorRunStatus.COMPLETED.value,
                )
                .order_by(ScanRunConnector.finished_at.desc().nulls_last())
                .limit(1)
            )
            change = f"connector:{job.connector_id}:{error}:{last_ok or 'never'}"
            body = (
                f"Scan '{claimed.profile_name}': {error}. Further failures with the same cause "
                "are not notified until a scan succeeds."
            )
        return NotificationEvent(
            user_id=claimed.user_id,
            event_type=NotificationEventType.CONNECTOR_ERROR,
            change=change,
            title=f"Connector {job.connector_id} failed",
            body=body,
            search_profile_id=claimed.profile_id,
            scan_run_id=job.scan_run_id,
            payload={"connector_id": job.connector_id, "attempts": claimed.attempt, "error": error},
            per_search=False,
        )

    async def _finish_failed(self, claimed: ClaimedJob, exc: Exception) -> None:
        job = claimed.job
        retryable = isinstance(exc, ConnectorError) and exc.retryable
        retry = retryable and claimed.attempt < claimed.max_attempts
        delay = 0.0
        if retry:
            delay = backoff_delay(
                claimed.attempt,
                base=self.settings.retry_base_seconds,
                cap=self.settings.retry_max_seconds,
                retry_after=exc.retry_after_seconds if isinstance(exc, RateLimited) else None,
            )
        async with session_scope() as session:
            src = await session.get_one(
                ScanRunConnector, job.scan_run_connector_id, with_for_update=True
            )
            now = await db_now(session)
            session.add(
                ScanError(
                    scan_run_id=job.scan_run_id,
                    connector_id=job.connector_id,
                    attempt=claimed.attempt,
                    error_type=type(exc).__name__,
                    message=str(exc)[:2000] or type(exc).__name__,
                    details=dict(getattr(exc, "details", {}) or {}),
                    retryable=retryable,
                )
            )
            if isinstance(exc, Blocked | SessionRequired):
                reason = "blocked" if isinstance(exc, Blocked) else "session_required"
                # The session that failed stops being used until its cookies are replaced. The
                # scan is not retried with another session; the next scan takes the next one.
                active_left = 0
                if claimed.session_id is not None:
                    active_left = await mark_session_failed(
                        session, claimed.session_id, SessionStatus(reason), str(exc)
                    )
                # Surface it on the Connectors page until the next successful health check:
                # down when no session is left, degraded while other sessions still work.
                connector = await session.get(Connector, job.connector_id)
                if connector is not None:
                    connector.health_status = (
                        HealthStatus.DEGRADED.value if active_left else HealthStatus.DOWN.value
                    )
                    connector.health_details = {
                        "reason": reason,
                        "error": str(exc)[:500],
                        "scan_run_id": str(job.scan_run_id),
                        **(
                            {"session": claimed.session_label, "active_sessions": active_left}
                            if claimed.session_id is not None
                            else {}
                        ),
                    }
                    connector.last_health_check_at = now
            if src.status != ConnectorRunStatus.RUNNING:
                return
            src.error = f"{type(exc).__name__}: {exc}"[:2000]
            if retry:
                src.status = ConnectorRunStatus.QUEUED.value
                src.enqueued_at = now + timedelta(seconds=delay)
            else:
                src.status = ConnectorRunStatus.FAILED.value
                src.finished_at = now
                profile = await session.get_one(SearchProfile, claimed.profile_id)
                await emit(
                    session,
                    await self._connector_error_event(session, claimed, exc),
                    profile=profile,
                )
                await finalize_run(session, job.scan_run_id, now)
        if retry:
            await enqueue_delayed(self.valkey, job, delay)
        log_fn = log.warning if retry else log.error
        log_fn(
            "job_failed",
            scan_run_id=str(job.scan_run_id),
            connector_id=job.connector_id,
            attempt=claimed.attempt,
            retry=retry,
            retry_in_seconds=round(delay, 2),
            error=f"{type(exc).__name__}: {exc}",
            exc_info=not isinstance(exc, ConnectorError),
        )
