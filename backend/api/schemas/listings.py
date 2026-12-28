"""Listing schemas. Field names follow the normalized listing model (blueprint 5.5)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from connectors.base.models import Seller


class ListingMatchOut(BaseModel):
    search_id: uuid.UUID
    deal_score: int
    score_breakdown: dict[str, Any]
    # How the score was computed: {"price_basis": "market", "market_median", "market_samples",
    # "price_vs_market_pct"} or {"price_basis": "range"} (Phase 5).
    score_details: dict[str, Any] = {}
    first_matched_at: datetime
    last_matched_at: datetime


class ListingOut(BaseModel):
    id: uuid.UUID
    marketplace: str
    external_id: str | None
    title: str
    description: str | None
    price: Decimal | None
    currency: str
    condition: str | None
    location: str | None
    url: str | None
    image_url: str | None
    seller: Seller
    source_created_at: datetime | None
    first_seen_at: datetime
    last_seen_at: datetime
    best_deal_score: int | None = None
    watched: bool = False
    matches: list[ListingMatchOut] = []


class PricePointOut(BaseModel):
    price: Decimal
    currency: str
    observed_at: datetime


class ListingDetailOut(ListingOut):
    images: list[str]
    price_history: list[PricePointOut]


class WatchOut(BaseModel):
    id: uuid.UUID
    listing_id: uuid.UUID
    created_at: datetime


class WatchlistItemOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    listing: ListingOut
