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


class ConnectorSessionIn(BaseModel):
    """Cookies of the owner's logged-in browser session.

    `cookies`: a list of cookie objects as exported by a browser extension (Cookie-Editor:
    name, value, domain, path, expirationDate, httpOnly, secure, sameSite), a Playwright
    `storage_state` object, or a `Cookie` header string.
    """

    model_config = ConfigDict(extra="forbid")

    cookies: list[dict[str, Any]] | dict[str, Any] | str


class ConnectorSessionOut(BaseModel):
    """Session status. Cookie values are never returned."""

    connector_id: str
    configured: bool
    cookie_count: int
    cookie_names: list[str]
    expires_at: datetime | None
    updated_at: datetime | None
