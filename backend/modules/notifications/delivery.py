"""Delivers pending inbox notifications as push messages to the owner's Android devices.

Runs as a loop inside the scheduler process. Rows are claimed with FOR UPDATE SKIP LOCKED, so
several scheduler instances never send the same notification twice. Delivery is at most once
per successful send; transient failures are retried up to `push_max_attempts` passes.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import Settings
from core.enums import DevicePlatform, NotificationStatus
from core.logging import get_logger
from core.models import Device, Notification
from modules.notifications.push import PushMessage, PushOutcome, PushSender

log = get_logger(__name__)

APP_SCHEME = "mpscanner"


def deep_link(notification: Notification) -> str:
    """Screen the app opens when the notification is tapped."""
    if notification.listing_id:
        return f"{APP_SCHEME}://listings/{notification.listing_id}"
    if notification.search_profile_id:
        return f"{APP_SCHEME}://scans/{notification.search_profile_id}"
    return f"{APP_SCHEME}://alerts"


def to_message(notification: Notification, token: str) -> PushMessage:
    return PushMessage(
        token=token,
        title=notification.title,
        body=notification.body,
        data={
            "notification_id": str(notification.id),
            "event_type": notification.event_type,
            "url": deep_link(notification),
        },
    )


@dataclass
class DeliveryStats:
    sent: int = 0
    skipped: int = 0
    failed: int = 0
    retried: int = 0
    devices_removed: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def touched(self) -> int:
        return self.sent + self.skipped + self.failed + self.retried


async def deliver_pending(
    session: AsyncSession, sender: PushSender, settings: Settings
) -> DeliveryStats:
    """One delivery pass. The caller commits."""
    stats = DeliveryStats()
    now: datetime = (await session.execute(select(func.now()))).scalar_one()  # DB clock
    oldest = now - timedelta(seconds=settings.push_max_age_seconds)
    rows = (
        await session.scalars(
            select(Notification)
            .where(Notification.status == NotificationStatus.PENDING.value)
            .order_by(Notification.created_at)
            .limit(settings.push_batch_size)
            .with_for_update(skip_locked=True)
        )
    ).all()

    for notification in rows:
        if notification.created_at < oldest:
            # Too old to be useful as a push (e.g. push was just enabled); keep it in the inbox.
            notification.status = NotificationStatus.SKIPPED.value
            stats.skipped += 1
            continue

        devices = (
            await session.scalars(
                select(Device).where(
                    Device.user_id == notification.user_id,
                    Device.platform == DevicePlatform.ANDROID.value,
                )
            )
        ).all()
        if not devices:
            notification.status = NotificationStatus.SKIPPED.value
            stats.skipped += 1
            continue

        sent = retry = False
        remaining = len(devices)
        for device in devices:
            result = await sender.send(to_message(notification, device.push_token))
            if result.outcome is PushOutcome.SENT:
                sent = True
            elif result.outcome is PushOutcome.UNREGISTERED:
                await session.execute(delete(Device).where(Device.id == device.id))
                remaining -= 1
                stats.devices_removed += 1
                log.info("push_device_removed", device_id=str(device.id), error=result.error)
            else:
                retry = retry or result.outcome is PushOutcome.RETRY
                if result.error:
                    stats.errors.append(result.error)
                log.warning(
                    "push_send_failed",
                    notification_id=str(notification.id),
                    device_id=str(device.id),
                    outcome=result.outcome.value,
                    error=result.error,
                )

        notification.delivery_attempts += 1
        if sent:
            notification.status = NotificationStatus.SENT.value
            notification.sent_at = now
            stats.sent += 1
        elif remaining == 0:
            notification.status = NotificationStatus.SKIPPED.value
            stats.skipped += 1
        elif retry and notification.delivery_attempts < settings.push_max_attempts:
            stats.retried += 1  # stays pending for the next pass
        else:
            notification.status = NotificationStatus.FAILED.value
            stats.failed += 1
    return stats
