from fastapi import APIRouter
from sqlalchemy import select

from api.dependencies.db import SessionDep
from api.schemas.connectors import (
    ConnectorHealthOut,
    ConnectorOut,
    ConnectorTestIn,
    ConnectorTestOut,
    ConnectorUpdate,
)
from connectors.base.models import SearchCriteria, SearchLocation
from connectors.health import run_health_check, run_test_search
from connectors.registry import available_connectors
from core.errors import NotFound
from core.models import Connector

router = APIRouter(prefix="/connectors", tags=["connectors"])


def _out(c: Connector, available: bool) -> ConnectorOut:
    caps = c.capabilities or {}
    return ConnectorOut(
        id=c.id,
        name=c.name,
        marketplace_id=c.marketplace_id,
        enabled=c.enabled,
        available=available,
        execution_strategy=c.execution_strategy,
        supports_search=bool(caps.get("supports_search")),
        supports_listing_details=bool(caps.get("supports_listing_details")),
        supports_price_tracking=bool(caps.get("supports_price_tracking")),
        supports_location_filter=bool(caps.get("supports_location_filter")),
        supports_pagination=bool(caps.get("supports_pagination")),
        concurrency=c.concurrency,
        timeout_seconds=c.timeout_seconds,
        max_attempts=c.max_attempts,
        health_status=c.health_status,
        last_health_check_at=c.last_health_check_at,
    )


async def _get(session: SessionDep, connector_id: str) -> Connector:
    c = await session.get(Connector, connector_id)
    if c is None:
        raise NotFound("Connector not found")
    return c


@router.get("", response_model=list[ConnectorOut])
async def list_connectors(session: SessionDep) -> list[ConnectorOut]:
    available = set(available_connectors())
    rows = (await session.scalars(select(Connector).order_by(Connector.id))).all()
    return [_out(c, c.id in available) for c in rows]


@router.patch("/{connector_id}", response_model=ConnectorOut)
async def update_connector(
    connector_id: str, body: ConnectorUpdate, session: SessionDep
) -> ConnectorOut:
    connector = await _get(session, connector_id)
    for field, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(connector, field, value)
    await session.commit()
    await session.refresh(connector)
    return _out(connector, connector.id in available_connectors())


@router.get("/{connector_id}/health", response_model=ConnectorHealthOut)
async def connector_health(connector_id: str, session: SessionDep) -> ConnectorHealthOut:
    connector = await _get(session, connector_id)
    status, details = await run_health_check(session, connector)
    await session.commit()
    assert connector.last_health_check_at is not None
    return ConnectorHealthOut(
        connector_id=connector.id,
        health_status=status,
        details=details,
        checked_at=connector.last_health_check_at,
    )


@router.post("/{connector_id}/test", response_model=ConnectorTestOut)
async def test_connector(
    connector_id: str, body: ConnectorTestIn, session: SessionDep
) -> ConnectorTestOut:
    connector = await _get(session, connector_id)
    criteria = SearchCriteria(
        keywords=body.keywords,
        price_min=body.price_min,
        price_max=body.price_max,
        currency=body.currency.upper(),
        location=SearchLocation.model_validate(body.location.model_dump())
        if body.location
        else None,
        condition=list(body.condition),
        max_results=body.max_results,
    )
    result = await run_test_search(connector, criteria)
    return ConnectorTestOut(
        connector_id=connector.id,
        ok=result.ok,
        duration_ms=result.duration_ms,
        results=result.results,
        invalid=result.invalid,
        error=result.error,
    )
