"""Data models shared by every connector.

`NormalizedListing` is the single output format of all connectors (blueprint 5.5).
`first_seen_at` / `last_seen_at` are assigned by the engine, not by connectors.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Seller(BaseModel):
    name: str | None = None
    rating: float | None = None


class Coordinates(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class NormalizedListing(BaseModel):
    model_config = ConfigDict(extra="forbid")

    marketplace: str
    external_id: str | None = None
    title: str = Field(min_length=1)
    description: str | None = None
    price: Decimal | None = Field(default=None, ge=0)
    currency: str = "MYR"
    condition: str | None = None
    location: str | None = None
    coordinates: Coordinates | None = None
    url: str | None = None
    image_url: str | None = None
    seller: Seller = Field(default_factory=Seller)
    source_created_at: datetime | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class SearchLocation(BaseModel):
    country: str | None = None
    state: str | None = None
    city: str | None = None
    radius_km: float | None = Field(default=None, gt=0)
    coordinates: Coordinates | None = None


class SearchCriteria(BaseModel):
    """What a connector is asked to search for. Built from a search profile."""

    keywords: list[str] = Field(default_factory=list)
    required_keywords: list[str] = Field(default_factory=list)
    exclude_keywords: list[str] = Field(default_factory=list)
    price_min: Decimal | None = None
    price_max: Decimal | None = None
    currency: str = "MYR"
    # The single area a marketplace request covers. Connectors read this one.
    location: SearchLocation | None = None
    # Every area of the search (a listing may be in any of them); empty = anywhere.
    locations: list[SearchLocation] = Field(default_factory=list)
    condition: list[str] = Field(default_factory=list)
    # Per search area: a search with several areas may return up to this many for each.
    max_results: int = Field(default=100, ge=1, le=1000)

    def areas(self) -> list["SearchCriteria"]:
        """One criteria per search area, with `location` set to that area. A search without
        `locations` gives itself back (its `location`, if any, is the only area)."""
        if not self.locations:
            return [self]
        return [self.model_copy(update={"location": loc}) for loc in self.locations]

    def query_terms(self) -> list[str]:
        """Terms a connector should send to the marketplace search."""
        terms = self.keywords or self.required_keywords
        return list(dict.fromkeys(t.strip() for t in terms if t.strip()))
