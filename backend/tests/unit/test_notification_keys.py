import uuid

from core.enums import NotificationEventType
from modules.notifications.events import event_key


def test_event_key_depends_on_every_component() -> None:
    u, p, listing = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    base = {
        "user_id": u,
        "search_profile_id": p,
        "listing_id": listing,
        "event_type": NotificationEventType.NEW_LISTING,
        "change": "match",
    }
    k = event_key(**base)  # type: ignore[arg-type]
    assert k == event_key(**base)  # type: ignore[arg-type]
    for field, value in (
        ("user_id", uuid.uuid4()),
        ("search_profile_id", uuid.uuid4()),
        ("listing_id", uuid.uuid4()),
        ("event_type", NotificationEventType.PRICE_DROP),
        ("change", "other"),
    ):
        assert event_key(**{**base, field: value}) != k  # type: ignore[arg-type]
