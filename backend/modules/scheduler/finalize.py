"""Derive a scan run's final status from its connector runs."""

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.enums import (
    TERMINAL_CONNECTOR_RUN_STATUSES,
    TERMINAL_RUN_STATUSES,
    ConnectorRunStatus,
    NotificationEventType,
    ScanRunStatus,
)
from core.logging import get_logger
from core.models import ScanRun, ScanRunConnector, SearchProfile
from modules.notifications.events import NotificationEvent
from modules.notifications.service import emit

log = get_logger(__name__)


def derive_status(statuses: list[str]) -> ScanRunStatus | None:
    if not statuses or any(s not in TERMINAL_CONNECTOR_RUN_STATUSES for s in statuses):
        return None
    if any(s == ConnectorRunStatus.PAUSED for s in statuses):
        return ScanRunStatus.PAUSED
    if all(s == ConnectorRunStatus.COMPLETED for s in statuses):
        return ScanRunStatus.COMPLETED
    if any(s == ConnectorRunStatus.COMPLETED for s in statuses):
        return ScanRunStatus.PARTIAL
    return ScanRunStatus.FAILED


async def finalize_run(session: AsyncSession, scan_run_id: uuid.UUID, now: datetime) -> ScanRun:
    run = (
        await session.scalars(
            select(ScanRun)
            .where(ScanRun.id == scan_run_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).one()
    if run.status in TERMINAL_RUN_STATUSES:
        return run
    connectors = (
        await session.scalars(
            select(ScanRunConnector)
            .where(ScanRunConnector.scan_run_id == scan_run_id)
            .execution_options(populate_existing=True)
        )
    ).all()
    status = derive_status([c.status for c in connectors])
    if status is None:
        return run
    run.status = status.value
    run.finished_at = now
    run.listings_found = sum(c.listings_found for c in connectors)
    run.new_matches = sum(c.new_matches for c in connectors)
    errors = [
        f"{c.connector_id}: {c.error}" for c in connectors if c.error and c.status == "failed"
    ]
    run.error = "; ".join(errors) or None
    log.info(
        "scan_run_finished",
        scan_run_id=str(run.id),
        status=run.status,
        listings_found=run.listings_found,
        new_matches=run.new_matches,
    )
    if status in (ScanRunStatus.COMPLETED, ScanRunStatus.PARTIAL):
        profile = await session.get_one(SearchProfile, run.search_profile_id)
        await emit(
            session,
            NotificationEvent(
                user_id=profile.user_id,
                event_type=NotificationEventType.SEARCH_COMPLETED,
                change=str(run.id),
                title=f"Scan '{profile.name}' {status.value}",
                body=f"{run.listings_found} listings checked, {run.new_matches} new matches.",
                search_profile_id=profile.id,
                scan_run_id=run.id,
                payload={"status": status.value},
            ),
            profile=profile,
        )
    return run
