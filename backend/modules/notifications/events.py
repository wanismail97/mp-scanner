"""Notification events and their deduplication keys (blueprint section 9.3)."""

import hashlib
import uuid
from dataclasses import dataclass, field
from typing import Any

from core.enums import NotificationEventType


def event_key(
    *,
    user_id: uuid.UUID,
    search_profile_id: uuid.UUID | None,
    listing_id: uuid.UUID | None,
    event_type: NotificationEventType,
    change: str,
) -> str:
    raw = "|".join(
        [
            str(user_id),
            str(search_profile_id or ""),
            str(listing_id or ""),
            event_type.value,
            change,
        ]
    )
    return hashlib.sha256(raw.encode()).hexdigest()


@dataclass
class NotificationEvent:
    user_id: uuid.UUID
    event_type: NotificationEventType
    change: str
    title: str
    body: str | None = None
    search_profile_id: uuid.UUID | None = None
    listing_id: uuid.UUID | None = None
    scan_run_id: uuid.UUID | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    # False: the key ignores the search, so one event covers every search of the user (the
    # notification still links to the search that raised it).
    per_search: bool = True

    @property
    def key(self) -> str:
        return event_key(
            user_id=self.user_id,
            search_profile_id=self.search_profile_id if self.per_search else None,
            listing_id=self.listing_id,
            event_type=self.event_type,
            change=self.change,
        )
