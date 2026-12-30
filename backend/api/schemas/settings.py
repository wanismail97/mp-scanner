"""User settings and server feature flags (Phase 5)."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from api.schemas.searches import Keyword
from core.app_settings import MAX_CONNECTOR_SESSION_LIMIT

ChatId = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^(-?\d{1,20}|@[A-Za-z0-9_]{5,32})$"),
]


class FeaturesOut(BaseModel):
    telegram: bool
    keyword_suggestions: bool


class TelegramSettingsOut(BaseModel):
    available: bool  # a bot token is configured on the server
    enabled: bool
    chat_id: str | None


class TelegramSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    chat_id: ChatId | None = None


class TelegramTestOut(BaseModel):
    ok: bool


class KeywordSuggestionsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=200)
    keywords: list[Keyword] = Field(default_factory=list, max_length=50)
    required_keywords: list[Keyword] = Field(default_factory=list, max_length=50)
    exclude_keywords: list[Keyword] = Field(default_factory=list, max_length=50)


class KeywordSuggestionOut(BaseModel):
    keyword: str
    reason: str


class KeywordSuggestionsOut(BaseModel):
    suggestions: list[KeywordSuggestionOut]


class ConnectorSessionSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(
        ge=1,
        le=MAX_CONNECTOR_SESSION_LIMIT,
        description="Most cookie sessions one connector may hold",
    )


class ConnectorSessionSettingsOut(BaseModel):
    limit: int
    max_limit: int = MAX_CONNECTOR_SESSION_LIMIT
