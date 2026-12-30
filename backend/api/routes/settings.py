"""Server features, Telegram settings and AI keyword suggestions (Phase 5)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from api.dependencies.db import SessionDep
from api.dependencies.user import CurrentUser
from api.schemas.settings import (
    ConnectorSessionSettingsIn,
    ConnectorSessionSettingsOut,
    FeaturesOut,
    KeywordSuggestionOut,
    KeywordSuggestionsIn,
    KeywordSuggestionsOut,
    TelegramSettingsIn,
    TelegramSettingsOut,
    TelegramTestOut,
)
from core.app_settings import CONNECTOR_SESSION_LIMIT, connector_session_limit, set_setting
from core.config import get_settings
from core.errors import BadGateway, ServiceUnavailable, ValidationFailed
from core.models import User
from modules.ai.keywords import KeywordRequest, KeywordSuggester, SuggestionError
from modules.notifications.telegram import TelegramOutcome, TelegramSender

router = APIRouter(tags=["settings"])


def get_telegram_sender() -> TelegramSender | None:
    settings = get_settings()
    return TelegramSender(settings) if settings.telegram_bot_token else None


def get_keyword_suggester() -> KeywordSuggester | None:
    settings = get_settings()
    return KeywordSuggester(settings) if settings.anthropic_api_key else None


TelegramDep = Annotated[TelegramSender | None, Depends(get_telegram_sender)]
SuggesterDep = Annotated[KeywordSuggester | None, Depends(get_keyword_suggester)]


@router.get("/features", response_model=FeaturesOut)
async def features() -> FeaturesOut:
    settings = get_settings()
    return FeaturesOut(
        telegram=bool(settings.telegram_bot_token),
        keyword_suggestions=bool(settings.anthropic_api_key),
    )


def _telegram_out(user: User) -> TelegramSettingsOut:
    return TelegramSettingsOut(
        available=bool(get_settings().telegram_bot_token),
        enabled=user.telegram_enabled,
        chat_id=user.telegram_chat_id,
    )


@router.get("/settings/connector-sessions", response_model=ConnectorSessionSettingsOut)
async def get_connector_session_settings(session: SessionDep) -> ConnectorSessionSettingsOut:
    return ConnectorSessionSettingsOut(limit=await connector_session_limit(session))


@router.put("/settings/connector-sessions", response_model=ConnectorSessionSettingsOut)
async def put_connector_session_settings(
    body: ConnectorSessionSettingsIn, session: SessionDep
) -> ConnectorSessionSettingsOut:
    """Set the session limit. Lowering it keeps sessions already stored; it only stops new
    ones from being added until the count is below the limit."""
    await set_setting(session, CONNECTOR_SESSION_LIMIT, body.limit)
    await session.commit()
    return ConnectorSessionSettingsOut(limit=body.limit)


@router.get("/settings/telegram", response_model=TelegramSettingsOut)
async def get_telegram(user: CurrentUser) -> TelegramSettingsOut:
    return _telegram_out(user)


@router.put("/settings/telegram", response_model=TelegramSettingsOut)
async def put_telegram(
    body: TelegramSettingsIn, session: SessionDep, user: CurrentUser
) -> TelegramSettingsOut:
    if body.enabled and not body.chat_id:
        raise ValidationFailed("A chat ID is required to turn Telegram on")
    row = await session.get_one(User, user.id)
    row.telegram_enabled = body.enabled
    row.telegram_chat_id = body.chat_id
    await session.commit()
    await session.refresh(row)
    return _telegram_out(row)


@router.post("/settings/telegram/test", response_model=TelegramTestOut)
async def test_telegram(user: CurrentUser, sender: TelegramDep) -> TelegramTestOut:
    if sender is None:
        raise ServiceUnavailable("Telegram is not configured on this server")
    if not user.telegram_chat_id:
        raise ValidationFailed("Save a chat ID first")
    try:
        result = await sender.send(
            user.telegram_chat_id, "MP Scanner: test message. Telegram alerts are working."
        )
    finally:
        await sender.aclose()
    if result.outcome is TelegramOutcome.FAILED:
        raise ValidationFailed(f"Telegram rejected the message ({result.error})")
    if result.outcome is TelegramOutcome.RETRY:
        raise BadGateway(f"Telegram is not reachable right now ({result.error})")
    return TelegramTestOut(ok=True)


@router.post("/searches/keyword-suggestions", response_model=KeywordSuggestionsOut)
async def keyword_suggestions(
    body: KeywordSuggestionsIn, suggester: SuggesterDep
) -> KeywordSuggestionsOut:
    """Suggest alternative keywords with the Claude API. Nothing is saved."""
    if suggester is None:
        raise ServiceUnavailable("Keyword suggestions are not configured on this server")
    if not body.keywords and not body.required_keywords:
        raise ValidationFailed("Enter at least one keyword first")
    try:
        suggestions = await suggester.suggest(
            KeywordRequest(
                name=body.name,
                keywords=body.keywords,
                required_keywords=body.required_keywords,
                exclude_keywords=body.exclude_keywords,
            )
        )
    except SuggestionError as exc:
        raise BadGateway(f"Keyword suggestions are unavailable right now: {exc}") from exc
    return KeywordSuggestionsOut(
        suggestions=[KeywordSuggestionOut(keyword=s.keyword, reason=s.reason) for s in suggestions]
    )
