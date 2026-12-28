from datetime import datetime
from typing import Any

from fastapi import APIRouter, Response
from sqlalchemy import select

from api.dependencies.db import SessionDep
from api.schemas.connectors import (
    ConnectorHealthOut,
    ConnectorOut,
    ConnectorSessionIn,
    ConnectorSessionOut,
    ConnectorTestIn,
    ConnectorTestOut,
    ConnectorUpdate,
)
from connectors.base.connector import BaseConnector
from connectors.base.exceptions import ConfigurationError
from connectors.base.models import SearchCriteria, SearchLocation
from connectors.health import run_health_check, run_test_search, session_for
from connectors.registry import available_connectors
from connectors.sessions import delete_session, get_session_row, save_session
from core.errors import NotFound, ValidationFailed
from core.models import Connector, ConnectorSession

router = APIRouter(prefix="/connectors", tags=["connectors"])


def _effective_config(c: Connector) -> dict[str, Any]:
    cls = available_connectors().get(c.id)
    if cls is None:
        return dict(c.config or {})
    try:
        return cls.validate_config(dict(c.config or {}))
    except ConfigurationError:
        return dict(c.config or {})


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
        requires_session=bool(caps.get("requires_session")),
        concurrency=c.concurrency,
        timeout_seconds=c.timeout_seconds,
        max_attempts=c.max_attempts,
        health_status=c.health_status,
        health_details=dict(c.health_details or {}),
        last_health_check_at=c.last_health_check_at,
        config=_effective_config(c),
        config_overrides=dict(c.config or {}),
    )


def _class_of(connector: Connector) -> type[BaseConnector]:
    cls = available_connectors().get(connector.id)
    if cls is None:
        raise NotFound("Connector is not available in this build")
    return cls


def _session_out(connector_id: str, row: ConnectorSession | None) -> ConnectorSessionOut:
    if row is None:
        return ConnectorSessionOut(
            connector_id=connector_id,
            configured=False,
            cookie_count=0,
            cookie_names=[],
            expires_at=None,
            updated_at=None,
        )
    meta = row.session_metadata or {}
    return ConnectorSessionOut(
        connector_id=connector_id,
        configured=True,
        cookie_count=int(meta.get("cookie_count", 0)),
        cookie_names=list(meta.get("cookie_names", [])),
        expires_at=row.expires_at,
        updated_at=row.updated_at,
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
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if "config" in changes:
        try:
            _class_of(connector).validate_config(changes["config"])
        except ConfigurationError as exc:
            raise ValidationFailed(str(exc), details=exc.details.get("errors")) from exc
    for field, value in changes.items():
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
    result = await run_test_search(connector, criteria, await session_for(session, connector))
    return ConnectorTestOut(
        connector_id=connector.id,
        ok=result.ok,
        duration_ms=result.duration_ms,
        results=result.results,
        invalid=result.invalid,
        error=result.error,
    )


@router.get("/{connector_id}/session", response_model=ConnectorSessionOut)
async def get_connector_session(connector_id: str, session: SessionDep) -> ConnectorSessionOut:
    await _get(session, connector_id)
    return _session_out(connector_id, await get_session_row(session, connector_id))


@router.put("/{connector_id}/session", response_model=ConnectorSessionOut)
async def put_connector_session(
    connector_id: str, body: ConnectorSessionIn, session: SessionDep
) -> ConnectorSessionOut:
    """Store the owner's session cookies (encrypted) for a connector that requires a login."""
    connector = await _get(session, connector_id)
    cls = _class_of(connector)
    if not (connector.capabilities or {}).get("requires_session"):
        raise ValidationFailed("This connector does not use a session")
    try:
        data = cls.validate_session({"cookies": body.cookies})
    except ConfigurationError as exc:
        raise ValidationFailed(str(exc), details=exc.details.get("errors")) from exc
    expires = data.pop("expires_at", None)
    row = await save_session(
        session, connector_id, data, datetime.fromisoformat(expires) if expires else None
    )
    await session.commit()
    await session.refresh(row)
    return _session_out(connector_id, row)


@router.delete("/{connector_id}/session", status_code=204)
async def delete_connector_session(connector_id: str, session: SessionDep) -> Response:
    await _get(session, connector_id)
    await delete_session(session, connector_id)
    await session.commit()
    return Response(status_code=204)
