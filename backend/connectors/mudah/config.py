"""Mudah.my connector configuration.

The URL layout and parameter names below are the expected ones, NOT verified against the live
site from the development environment (no network access). Every value can be changed in
`connectors.config` (PATCH /connectors/mudah) without a code change.
"""

from pydantic import Field

from connectors.base.capabilities import ConnectorCapabilities, ConnectorMetadata
from connectors.base.http_connector import HttpConnectorConfig
from core.enums import ExecutionStrategy

METADATA = ConnectorMetadata(
    id="mudah",
    name="Mudah.my",
    marketplace_id="mudah",
    marketplace_name="Mudah.my",
    marketplace_base_url="https://www.mudah.my",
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
    default_max_attempts=3,
)

DEFAULT_REGIONS = {
    "Johor": "johor",
    "Kedah": "kedah",
    "Kelantan": "kelantan",
    "Melaka": "melaka",
    "Negeri Sembilan": "negeri-sembilan",
    "Pahang": "pahang",
    "Perak": "perak",
    "Perlis": "perlis",
    "Pulau Pinang": "penang",
    "Sabah": "sabah",
    "Sarawak": "sarawak",
    "Selangor": "selangor",
    "Terengganu": "terengganu",
    "Kuala Lumpur": "kuala-lumpur",
    "Labuan": "labuan",
    "Putrajaya": "putrajaya",
}


class MudahConfig(HttpConnectorConfig):
    base_url: str = "https://www.mudah.my"
    # `{region}` = slug from `regions` for the search's state, else `default_region`.
    search_path: str = "/{region}/for-sale"
    default_region: str = "malaysia"
    regions: dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_REGIONS))
    query_param: str = "q"
    page_param: str | None = "o"
    # Price filter parameters are sent only when set (the matching engine filters price anyway).
    price_min_param: str | None = None
    price_max_param: str | None = None
    extra_params: dict[str, str] = Field(default_factory=dict)
