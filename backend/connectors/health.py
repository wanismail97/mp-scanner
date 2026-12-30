"""Connector health checks and dry-run tests (used by the API)."""

import asyncio
import time
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from connectors.base.exceptions import ConnectorError
from connectors.base.models import NormalizedListing, SearchCriteria
from connectors.registry import available_connectors
from connectors.sessions import pick_session
from core.database import db_now
from core.enums import HealthStatus
from core.models import Connector
from modules.listings.normalizer import prepare_listing
from workers.pipeline import INVALID_LISTING_ERRORS, normalize_raw


async def session_for(session: AsyncSession, connector: Connector) -> dict[str, Any] | None:
    """The session next in turn, without moving the turn on (health checks, test searches)."""
    if not (connector.capabilities or {}).get("requires_session"):
        return None
    picked = await pick_session(session, connector.id, mark_used=False)
    return picked.data if picked else None


async def run_health_check(
    session: AsyncSession, connector: Connector
) -> tuple[str, dict[str, Any]]:
    cls = available_connectors().get(connector.id)
    if cls is None:
        status, details = HealthStatus.DISABLED.value, {"message": "Not available in this build"}
    elif not connector.enabled:
        status, details = HealthStatus.DISABLED.value, {"message": "Disabled"}
    else:
        instance = cls(connector.config, session=await session_for(session, connector))
        try:
            await instance.initialize()
            async with asyncio.timeout(connector.timeout_seconds):
                details = await instance.health_check()
            status = str(details.get("status", HealthStatus.UNKNOWN.value))
            if status not in {h.value for h in HealthStatus}:
                status = HealthStatus.UNKNOWN.value
        except (ConnectorError, TimeoutError) as exc:
            status, details = HealthStatus.DOWN.value, {"error": f"{type(exc).__name__}: {exc}"}
        finally:
            await instance.close()
    connector.health_status = status
    connector.health_details = details
    connector.last_health_check_at = await db_now(session)
    return status, details


@dataclass
class TestResult:
    ok: bool
    duration_ms: int
    results: list[NormalizedListing]
    invalid: int
    error: str | None


async def run_test_search(
    connector: Connector, criteria: SearchCriteria, session_data: dict[str, Any] | None = None
) -> TestResult:
    """Run a search without storing anything (dry run)."""
    cls = available_connectors().get(connector.id)
    start = time.perf_counter()
    if cls is None:
        return TestResult(False, 0, [], 0, "Connector not available in this build")
    instance = cls(connector.config, session=session_data)
    results: list[NormalizedListing] = []
    invalid = 0
    try:
        await instance.initialize()
        async with asyncio.timeout(connector.timeout_seconds):
            raw_items = await instance.search(criteria)
        for raw in raw_items[: criteria.max_results]:
            try:
                results.append(prepare_listing(await normalize_raw(instance, raw)).listing)
            except INVALID_LISTING_ERRORS:
                invalid += 1
        error = None
    except (ConnectorError, TimeoutError) as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        await instance.close()
    ms = int((time.perf_counter() - start) * 1000)
    return TestResult(error is None, ms, results, invalid, error)
