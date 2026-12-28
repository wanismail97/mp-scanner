"""Notification engine: stores each event exactly once in the notification inbox.

Rows start `pending`; `modules.notifications.delivery` pushes them to Android devices (FCM).
Other channels (web realtime, Telegram) are later phases.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from core.enums import DEFAULT_NOTIFICATION_EVENTS, NotificationEventType, NotificationStatus
from core.logging import get_logger
from core.models import Notification, SearchProfile
from modules.notifications.events import NotificationEvent

log = get_logger(__name__)


def profile_wants(profile: SearchProfile | None, event_type: NotificationEventType) -> bool:
    if profile is None:
        return True
    enabled: Sequence[str] = profile.notification_json or DEFAULT_NOTIFICATION_EVENTS
    return event_type.value in enabled


async def emit(
    session: AsyncSession,
    event: NotificationEvent,
    *,
    profile: SearchProfile | None = None,
) -> bool:
    """Insert the event if its key is new and the profile wants it. Returns True if stored."""
    if not profile_wants(profile, event.event_type):
        return False
    stmt = (
        insert(Notification)
        .values(
            id=uuid.uuid4(),
            user_id=event.user_id,
            search_profile_id=event.search_profile_id,
            listing_id=event.listing_id,
            scan_run_id=event.scan_run_id,
            event_type=event.event_type.value,
            event_key=event.key,
            title=event.title,
            body=event.body,
            payload=event.payload,
            status=NotificationStatus.PENDING.value,
        )
        .on_conflict_do_nothing(index_elements=[Notification.event_key])
        .returning(Notification.id)
    )
    inserted = (await session.execute(stmt)).scalar_one_or_none()
    if inserted is not None:
        log.info(
            "notification_event",
            event_type=event.event_type.value,
            notification_id=str(inserted),
            search_profile_id=str(event.search_profile_id or ""),
            listing_id=str(event.listing_id or ""),
        )
    return inserted is not None
