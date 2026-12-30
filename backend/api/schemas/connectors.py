import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from api.schemas.searches import Condition, LocationIn
from connectors.base.models import NormalizedListing


class MarketplaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    enabled: bool
    base_url: str | None


class MarketplaceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


class ConnectorUpdate(BaseModel):
    """Operational settings of a connector (blueprint 6.5: concurrency, timeout, retry)."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool | None = None
    concurrency: int | None = Field(default=None, ge=1, le=50)
    timeout_seconds: int | None = Field(default=None, ge=5, le=3600)
    max_attempts: int | None = Field(default=None, ge=1, le=10)
    # Connector-specific settings (URL layout, pacing, pages...). Replaces the stored overrides;
    # `{}` resets to defaults. Validated against the connector's config model (Phase 4).
    config: dict[str, Any] | None = None


class ConnectorOut(BaseModel):
    """Connector metadata (blueprint 5.4)."""

    id: str
    name: str
    marketplace_id: str
    enabled: bool
    available: bool
    execution_strategy: str
    supports_search: bool
    supports_listing_details: bool
    supports_price_tracking: bool
    supports_location_filter: bool
    supports_pagination: bool
    requires_session: bool
    concurrency: int
    timeout_seconds: int
    max_attempts: int
    health_status: str
    health_details: dict[str, Any]
    last_health_check_at: datetime | None
    # Effective connector settings (defaults + stored overrides) and the overrides alone.
    config: dict[str, Any]
    config_overrides: dict[str, Any]


class ConnectorHealthOut(BaseModel):
    connector_id: str
    health_status: str
    details: dict[str, Any]
    checked_at: datetime


class ConnectorTestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    keywords: list[str] = Field(min_length=1, max_length=10)
    price_min: Decimal | None = Field(default=None, ge=0)
    price_max: Decimal | None = Field(default=None, ge=0)
    currency: str = "MYR"
    location: LocationIn | None = None
    condition: list[Condition] = Field(default_factory=list)
    max_results: int = Field(default=10, ge=1, le=50)


class ConnectorTestOut(BaseModel):
    connector_id: str
    ok: bool
    duration_ms: int
    results: list[NormalizedListing]
    invalid: int
    error: str | None


Cookies = list[dict[str, Any]] | dict[str, Any] | str


class ConnectorSessionIn(BaseModel):
    """Cookies of one logged-in browser session (one account).

    `cookies`: a list of cookie objects as exported by a browser extension (Cookie-Editor:
    name, value, domain, path, expirationDate, httpOnly, secure, sameSite), a Playwright
    `storage_state` object, or a `Cookie` header string. `label`: a name to tell sessions
    apart (default "Session N").
    """

    model_config = ConfigDict(extra="forbid")

    label: str = Field(default="", max_length=80)
    cookies: Cookies


class ConnectorSessionUpdate(BaseModel):
    """Rename a session and/or replace its cookies (which makes it active again)."""

    model_config = ConfigDict(extra="forbid")

    label: str | None = Field(default=None, min_length=1, max_length=80)
    cookies: Cookies | None = None


class ConnectorSessionOut(BaseModel):
    """One stored session. Cookie values are never returned."""

    id: uuid.UUID
    connector_id: str
    label: str
    status: str = Field(
        description="active | expired | session_required | blocked | unreadable. "
        "Only active sessions are used by scans."
    )
    cookie_count: int
    cookie_names: list[str]
    expires_at: datetime | None
    last_used_at: datetime | None
    use_count: int
    last_error: str | None
    created_at: datetime
    updated_at: datetime


class ConnectorSessionsOut(BaseModel):
    """Sessions of a connector, in the order they were added. Scans use the active ones in
    turn (least recently used first)."""

    limit: int = Field(description="Most sessions one connector may hold (Settings)")
    active: int
    items: list[ConnectorSessionOut]
