"""Telegram delivery (blueprint 9.2, optional channel; Phase 5).

The server owner creates a bot with @BotFather and sets `MPS_TELEGRAM_BOT_TOKEN`. Each user
enters their chat ID in Settings and turns Telegram on. Pending notifications are sent by a loop
in the scheduler, claimed with FOR UPDATE SKIP LOCKED like push delivery, and tracked in
`notifications.telegram_status` independently of push.
"""

import enum
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import Settings
from core.enums import NotificationStatus
from core.logging import get_logger
from core.models import Notification, User

log = get_logger(__name__)

MAX_TEXT = 4000  # Telegram limit is 4096 characters


class TelegramOutcome(enum.StrEnum):
    SENT = "sent"
    RETRY = "retry"  # rate limited, server or network error
    FAILED = "failed"  # bad chat ID, bot blocked, bad token


@dataclass(frozen=True)
class TelegramResult:
    outcome: TelegramOutcome
    error: str | None = None


class TelegramSender:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        if not settings.telegram_bot_token:
            raise ValueError("MPS_TELEGRAM_BOT_TOKEN is not set")
        self._url = (
            f"{settings.telegram_api_base.rstrip('/')}/bot{settings.telegram_bot_token}/sendMessage"
        )
        self._client = client or httpx.AsyncClient(timeout=settings.telegram_timeout_seconds)

    async def send(self, chat_id: str, text: str) -> TelegramResult:
        try:
            response = await self._client.post(
                self._url,
                json={
                    "chat_id": chat_id,
                    "text": text[:MAX_TEXT],
                    "disable_web_page_preview": False,
                },
            )
        except httpx.HTTPError as exc:
            return TelegramResult(TelegramOutcome.RETRY, f"network: {type(exc).__name__}")
        if response.status_code == 200:
            return TelegramResult(TelegramOutcome.SENT)
        try:
            description = str(response.json().get("description", ""))
        except ValueError:
            description = response.text[:200]
        error = f"{response.status_code}: {description}"
        if response.status_code == 429 or response.status_code >= 500:
            return TelegramResult(TelegramOutcome.RETRY, error)
        return TelegramResult(TelegramOutcome.FAILED, error)

    async def aclose(self) -> None:
        await self._client.aclose()


def message_text(notification: Notification) -> str:
    parts = [notification.title]
    if notification.body:
        parts.append(notification.body)
    url = (notification.payload or {}).get("url")
    if url:
        parts.append(str(url))
    return "\n".join(parts)


@dataclass
class TelegramStats:
    sent: int = 0
    skipped: int = 0
    failed: int = 0
    retried: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def touched(self) -> int:
        return self.sent + self.skipped + self.failed + self.retried


async def deliver_telegram(
    session: AsyncSession, sender: TelegramSender, settings: Settings
) -> TelegramStats:
    """One delivery pass. The caller commits."""
    stats = TelegramStats()
    now: datetime = (await session.execute(select(func.now()))).scalar_one()
    oldest = now - timedelta(seconds=settings.telegram_max_age_seconds)
    rows = (
        await session.execute(
            select(Notification, User)
            .join(User, User.id == Notification.user_id)
            .where(Notification.telegram_status == NotificationStatus.PENDING.value)
            .order_by(Notification.created_at)
            .limit(settings.telegram_batch_size)
            .with_for_update(of=Notification, skip_locked=True)
        )
    ).all()
    for notification, user in rows:
        if (
            notification.created_at < oldest
            or not user.telegram_enabled
            or not user.telegram_chat_id
        ):
            notification.telegram_status = NotificationStatus.SKIPPED.value
            stats.skipped += 1
            continue
        result = await sender.send(user.telegram_chat_id, message_text(notification))
        notification.telegram_attempts += 1
        if result.outcome is TelegramOutcome.SENT:
            notification.telegram_status = NotificationStatus.SENT.value
            stats.sent += 1
            continue
        if result.error:
            stats.errors.append(result.error)
        log.warning(
            "telegram_send_failed",
            notification_id=str(notification.id),
            outcome=result.outcome.value,
            error=result.error,
        )
        if (
            result.outcome is TelegramOutcome.RETRY
            and notification.telegram_attempts < settings.telegram_max_attempts
        ):
            stats.retried += 1
        else:
            notification.telegram_status = NotificationStatus.FAILED.value
            stats.failed += 1
    return stats
