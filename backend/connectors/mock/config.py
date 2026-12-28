"""Mock connector configuration.

The mock connector exists for development and automated tests only. Everything it
produces is tagged `marketplace="mock"` and `raw.mock=True` so it can never be mistaken
for real marketplace data.
"""

from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from connectors.base.capabilities import ConnectorCapabilities, ConnectorMetadata
from core.enums import ExecutionStrategy

METADATA = ConnectorMetadata(
    id="mock",
    name="Mock Marketplace",
    marketplace_id="mock",
    marketplace_name="Mock Marketplace (test data)",
    marketplace_base_url="https://mock.mp-scanner.invalid",
    execution_strategy=ExecutionStrategy.MOCK,
    capabilities=ConnectorCapabilities(
        supports_search=True,
        supports_listing_details=True,
        supports_price_tracking=True,
        supports_location_filter=True,
        supports_pagination=False,
    ),
    default_concurrency=2,
    default_timeout_seconds=30,
    default_max_attempts=3,
    enabled_by_default=True,
)


class MockItem(BaseModel):
    """Raw item shape of the fake marketplace (deliberately different from the normalized model)."""

    item_id: str
    name: str
    body: str | None = None
    amount: Decimal | None = None
    ccy: str = "MYR"
    state: str | None = None
    area: str | None = None
    lat: float | None = None
    lon: float | None = None
    cond: str | None = None
    link: str | None = None
    photo: str | None = None
    seller_name: str | None = None
    seller_score: float | None = None
    posted_at: str | None = None


class MockConfig(BaseModel):
    # Fixed catalogue. When set, search returns these items (filtered by query terms).
    items: list[MockItem] | None = None
    # Items generated per query term when `items` is not set.
    items_per_keyword: int = Field(default=5, ge=0, le=50)
    # Simulated latency, failures and errors (for testing timeouts, retries, cancellation).
    delay_seconds: float = Field(default=0.0, ge=0)
    fail_times: int = Field(default=0, ge=0)
    fail_retryable: bool = True
    healthy: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MockConfig":
        return cls.model_validate(data)
