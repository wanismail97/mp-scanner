"""Search profile schemas (blueprint sections 2.2, 7.3 and 11.4)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from connectors.base.models import Coordinates
from core.config import get_settings
from core.enums import NotificationEventType
from modules.matching.keywords import is_valid_keyword


def _check_keyword(value: str) -> str:
    if not is_valid_keyword(value):
        raise ValueError("keyword must contain at least one letter or number")
    return value


Keyword = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_check_keyword),
]
Condition = Literal["new", "like_new", "used", "refurbished", "for_parts"]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Za-z]{3}$")]


class LocationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    country: str | None = Field(default=None, max_length=2)
    state: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    radius_km: float | None = Field(default=None, gt=0, le=1000)
    coordinates: Coordinates | None = None


MAX_LOCATIONS = 20


def _merge_location(
    location: LocationIn | None, locations: list[LocationIn] | None
) -> list[LocationIn] | None:
    """Fold the single `location` (blueprint 2.2 form) into `locations`; drop duplicates."""
    if location is not None:
        if locations:
            raise ValueError("Send either location or locations, not both")
        locations = [location]
    if locations is None:
        return None
    unique: dict[str, LocationIn] = {}
    for loc in locations:
        unique.setdefault(loc.model_dump_json(exclude_none=True), loc)
    return list(unique.values())


def _check_interval(value: int | None) -> int | None:
    minimum = get_settings().min_interval_seconds
    if value is not None and value < minimum:
        raise ValueError(f"interval_seconds must be at least {minimum}")
    return value


class _SearchFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def _validate(self) -> Self:
        _check_interval(getattr(self, "interval_seconds", None))
        lo, hi = getattr(self, "price_min", None), getattr(self, "price_max", None)
        if lo is not None and hi is not None and lo > hi:
            raise ValueError("price_min must not be greater than price_max")
        return self


class SearchCriteriaIn(_SearchFields):
    """Every search setting except the name; also the body of a search template (Phase 5)."""

    keywords: list[Keyword] = Field(default_factory=list, max_length=50)
    required_keywords: list[Keyword] = Field(default_factory=list, max_length=50)
    exclude_keywords: list[Keyword] = Field(default_factory=list, max_length=50)
    price_min: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    price_max: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    currency: Currency = "MYR"
    # Search areas; a listing matches when it is in any of them. Empty = anywhere.
    locations: list[LocationIn] = Field(default_factory=list, max_length=MAX_LOCATIONS)
    # Single-area form from blueprint 2.2, accepted on input and folded into `locations`.
    location: LocationIn | None = None
    condition: list[Condition] = Field(default_factory=list)
    marketplaces: list[str] = Field(min_length=1)
    interval_seconds: int = Field(default=300, gt=0)
    duration_seconds: int | None = Field(default=86400, gt=0)  # null = until manually stopped
    notifications: list[NotificationEventType] | None = None

    @model_validator(mode="after")
    def _needs_keyword(self) -> Self:
        if not self.keywords and not self.required_keywords:
            raise ValueError("At least one keyword or required keyword is needed")
        self.locations = _merge_location(self.location, self.locations) or []
        self.location = None
        return self


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class SearchCreate(SearchCriteriaIn):
    name: Name


class TemplateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    criteria: SearchCriteriaIn


class TemplateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    criteria: SearchCriteriaIn | None = None


class TemplateFromSearchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name


class TemplateOut(BaseModel):
    id: uuid.UUID
    name: str
    criteria: SearchCriteriaIn
    created_at: datetime
    updated_at: datetime


class SearchUpdate(_SearchFields):
    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
        | None
    ) = None
    keywords: list[Keyword] | None = Field(default=None, max_length=50)
    required_keywords: list[Keyword] | None = Field(default=None, max_length=50)
    exclude_keywords: list[Keyword] | None = Field(default=None, max_length=50)
    price_min: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    price_max: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    currency: Currency | None = None
    locations: list[LocationIn] | None = Field(default=None, max_length=MAX_LOCATIONS)
    location: LocationIn | None = None
    condition: list[Condition] | None = None
    marketplaces: list[str] | None = Field(default=None, min_length=1)
    interval_seconds: int | None = Field(default=None, gt=0)
    duration_seconds: int | None = Field(default=None, gt=0)
    notifications: list[NotificationEventType] | None = None

    def locations_update(self) -> list[LocationIn] | None:
        """New search areas, or None when the request does not change them. `location: null`
        (single-area form) clears them, like `locations: []`."""
        fields = self.model_fields_set
        if "location" in fields and "locations" in fields:
            raise ValueError("Send either location or locations, not both")
        if "location" in fields:
            return [self.location] if self.location else []
        if "locations" in fields:
            return _merge_location(None, self.locations) or []
        return None

    @model_validator(mode="after")
    def _one_location_form(self) -> Self:
        self.locations_update()
        return self


class ScheduleOut(BaseModel):
    interval_seconds: int
    duration_seconds: int | None
    starts_at: datetime | None
    ends_at: datetime | None
    next_run_at: datetime | None
    last_run_at: datetime | None
    status: str


class SearchOut(BaseModel):
    id: uuid.UUID
    name: str
    keywords: list[str]
    required_keywords: list[str]
    exclude_keywords: list[str]
    price_min: Decimal | None
    price_max: Decimal | None
    currency: str
    locations: list[LocationIn]
    # First of `locations` (blueprint 2.2 single-area form); null = anywhere.
    location: LocationIn | None
    condition: list[str]
    marketplaces: list[str]
    notifications: list[str]
    status: str
    schedule: ScheduleOut
    created_at: datetime
    updated_at: datetime


class ScanRunConnectorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    connector_id: str
    status: str
    attempt: int
    listings_found: int
    new_matches: int
    started_at: datetime | None
    finished_at: datetime | None
    error: str | None


class ScanRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slot_at: datetime
    status: str
    listings_found: int
    new_matches: int
    queued_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error: str | None
    connectors: list[ScanRunConnectorOut]


class ScanRunHistoryOut(ScanRunOut):
    search_id: uuid.UUID
    search_name: str
