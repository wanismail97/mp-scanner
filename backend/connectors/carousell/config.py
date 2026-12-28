"""Carousell Malaysia connector configuration.

URL layout and parameter names are the expected ones, NOT verified against the live site from
the development environment. All can be changed in `connectors.config`.
"""

from pydantic import Field

from connectors.base.capabilities import ConnectorCapabilities, ConnectorMetadata
from connectors.base.http_connector import HttpConnectorConfig
from core.enums import ExecutionStrategy

METADATA = ConnectorMetadata(
    id="carousell",
    name="Carousell",
    marketplace_id="carousell",
    marketplace_name="Carousell",
    marketplace_base_url="https://www.carousell.com.my",
    execution_strategy=ExecutionStrategy.HTTP,
    capabilities=ConnectorCapabilities(
        supports_search=True,
        supports_listing_details=False,
        supports_price_tracking=True,
        supports_location_filter=False,
        supports_pagination=False,
    ),
    default_concurrency=1,
    default_timeout_seconds=120,
    default_max_attempts=3,
)


class CarousellConfig(HttpConnectorConfig):
    base_url: str = "https://www.carousell.com.my"
    # `{query}` is URL-encoded. The search page lists the first results only.
    search_path: str = "/search/{query}"
    max_pages: int = Field(default=1, ge=1, le=20)
    sort_param: str | None = "sort_by"
    sort_newest_value: str = "3"
    price_min_param: str | None = "price_start"
    price_max_param: str | None = "price_end"
    listing_path: str = "/p/{id}/"
    extra_params: dict[str, str] = Field(default_factory=dict)
