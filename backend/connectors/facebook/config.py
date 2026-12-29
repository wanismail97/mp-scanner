"""Facebook Marketplace connector configuration.

Runs on the browser worker (Playwright) with the owner's own Facebook session (cookies set
with PUT /connectors/facebook/session). Automated access with a personal account is against
Meta's terms; the account may be restricted. The owner accepted this risk (Phase 4 decision).

The URL layout and location slugs are expected values, NOT verified from the development
environment. They can be changed in `connectors.config`; a location can also be a numeric
Facebook location id.
"""

from pydantic import BaseModel, ConfigDict, Field

from connectors.base.capabilities import ConnectorCapabilities, ConnectorMetadata
from core.enums import ExecutionStrategy

METADATA = ConnectorMetadata(
    id="facebook",
    name="Facebook Marketplace",
    marketplace_id="facebook",
    marketplace_name="Facebook Marketplace",
    marketplace_base_url="https://www.facebook.com/marketplace",
    execution_strategy=ExecutionStrategy.BROWSER,
    capabilities=ConnectorCapabilities(
        supports_search=True,
        supports_listing_details=False,
        supports_price_tracking=True,
        supports_location_filter=True,
        supports_pagination=True,
        requires_session=True,
    ),
    default_concurrency=1,
    default_timeout_seconds=180,
    default_max_attempts=2,
)

DEFAULT_LOCATIONS = {
    "Johor": "johorbahru",
    "Kedah": "alor-setar-kedah",
    "Kelantan": "kota-bharu-kelantan",
    "Melaka": "melaka",
    "Negeri Sembilan": "seremban-negeri-sembilan",
    "Pahang": "kuantan-pahang",
    "Perak": "ipoh",
    "Perlis": "kangar-perlis",
    "Pulau Pinang": "george-town-penang",
    "Sabah": "kotakinabalu",
    "Sarawak": "kuching",
    "Selangor": "shahalam",
    "Terengganu": "kuala-marang-terengganu",
    "Kuala Lumpur": "kualalumpur",
    "Labuan": "labuan",
    "Putrajaya": "putrajaya",
}

REQUIRED_COOKIES = ("c_user", "xs")


class FacebookConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_url: str = "https://www.facebook.com"
    # `{location}` = slug or numeric id; `{query}` is URL-encoded.
    search_path: str = "/marketplace/{location}/search/"
    # Used for an area whose state has no slug in `locations` (e.g. a city-only area).
    default_location: str = "kualalumpur"
    locations: dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_LOCATIONS))
    default_radius_km: int = Field(default=40, ge=1, le=500)
    # A search without areas ("anywhere") has no nationwide form on Facebook, so it searches
    # around each of these places with `anywhere_radius_km`. The defaults cover Peninsular
    # Malaysia (Kuala Lumpur), Sarawak (Kuching) and Sabah (Kota Kinabalu). Empty = only
    # `default_location` with `default_radius_km`.
    anywhere_locations: list[str] = Field(
        default_factory=lambda: ["kualalumpur", "kuching", "kotakinabalu"], max_length=10
    )
    anywhere_radius_km: int = Field(default=500, ge=1, le=500)
    sort: str = "creation_time_descend"
    # How many times to scroll for more results (each loads another batch).
    max_scrolls: int = Field(default=3, ge=0, le=20)
    scroll_wait_seconds: float = Field(default=2.0, ge=0.2, le=30)
    navigation_timeout_seconds: float = Field(default=45.0, gt=0, le=180)
    skip_sold: bool = True
    user_agent: str | None = None
    health_query: str = "iphone"
