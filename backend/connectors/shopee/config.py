"""Shopee Malaysia connector configuration.

Uses the JSON search endpoint the Shopee website calls. Shopee commonly answers automated
requests with an anti-bot verification error; the connector then reports `blocked` and stops
(MP Scanner does not bypass it). Endpoint and parameters are NOT verified from the development
environment and can be changed in `connectors.config`.
"""

from pydantic import Field

from connectors.base.capabilities import ConnectorCapabilities, ConnectorMetadata
from connectors.base.http_connector import HttpConnectorConfig
from core.enums import ExecutionStrategy

METADATA = ConnectorMetadata(
    id="shopee",
    name="Shopee",
    marketplace_id="shopee",
    marketplace_name="Shopee",
    marketplace_base_url="https://shopee.com.my",
    execution_strategy=ExecutionStrategy.HTTP,
    capabilities=ConnectorCapabilities(
        supports_search=True,
        supports_listing_details=False,
        supports_price_tracking=True,
        supports_location_filter=True,
        supports_pagination=True,
    ),
    default_concurrency=1,
    default_timeout_seconds=120,
    default_max_attempts=2,
)


class ShopeeConfig(HttpConnectorConfig):
    base_url: str = "https://shopee.com.my"
    search_api_path: str = "/api/v4/search/search_items"
    page_size: int = Field(default=60, ge=1, le=100)
    sort_by: str = "ctime"  # newest first
    image_base_url: str = "https://down-my.img.susercontent.com/file"
    # Shopee stores prices as integers scaled by this factor.
    price_scale: int = 100000
    send_location_filter: bool = True
    extra_params: dict[str, str] = Field(
        default_factory=lambda: {
            "page_type": "search",
            "scenario": "PAGE_GLOBAL_SEARCH",
            "version": "2",
        }
    )
