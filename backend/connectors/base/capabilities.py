"""Connector capability and metadata descriptions (blueprint section 5.4)."""

from pydantic import BaseModel, ConfigDict

from core.enums import ExecutionStrategy


class ConnectorCapabilities(BaseModel):
    model_config = ConfigDict(frozen=True)

    supports_search: bool = True
    supports_listing_details: bool = False
    supports_price_tracking: bool = False
    supports_location_filter: bool = False
    supports_pagination: bool = False
    # Needs a user-provided session (cookies) stored with POST /connectors/{id}/sessions.
    requires_session: bool = False


class ConnectorMetadata(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    marketplace_id: str
    marketplace_name: str
    marketplace_base_url: str | None = None
    execution_strategy: ExecutionStrategy
    capabilities: ConnectorCapabilities
    default_concurrency: int = 1
    default_timeout_seconds: int = 120
    default_max_attempts: int = 3
    # Real marketplaces start disabled: the owner enables them on the Marketplaces/Connectors pages.
    enabled_by_default: bool = False
