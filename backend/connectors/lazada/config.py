"""Lazada Malaysia connector configuration.

Uses the JSON variant of the catalog page (`?ajax=true`) that the Lazada website loads.
Lazada often answers automated requests with a slider CAPTCHA ("punish" page); the connector
then reports `blocked` and stops (MP Scanner does not bypass it). NOT verified from the
development environment; endpoint and parameters can be changed in `connectors.config`.
"""

from pydantic import Field

from connectors.base.capabilities import ConnectorCapabilities, ConnectorMetadata
from connectors.base.http_connector import HttpConnectorConfig
from core.enums import ExecutionStrategy

METADATA = ConnectorMetadata(
    id="lazada",
    name="Lazada",
    marketplace_id="lazada",
    marketplace_name="Lazada",
    marketplace_base_url="https://www.lazada.com.my",
    execution_strategy=ExecutionStrategy.HTTP,
    capabilities=ConnectorCapabilities(
        supports_search=True,
        supports_listing_details=False,
        supports_price_tracking=True,
        supports_location_filter=False,
        supports_pagination=True,
    ),
    default_concurrency=1,
    default_timeout_seconds=120,
    default_max_attempts=2,
)


class LazadaConfig(HttpConnectorConfig):
    base_url: str = "https://www.lazada.com.my"
    catalog_path: str = "/catalog/"
    # Empty = Lazada's default ordering (best match); Lazada has no "newest" sort.
    sort: str | None = None
    extra_params: dict[str, str] = Field(default_factory=lambda: {"ajax": "true"})
