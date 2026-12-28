"""Shared enumerations. Stored as text in the database."""

from enum import StrEnum


class SearchStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    EXPIRED = "expired"


class ScheduleStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"  # "WaitingNextRun" when no run is in flight
    PAUSED = "paused"
    EXPIRED = "expired"


class ScanRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    PAUSED = "paused"


TERMINAL_RUN_STATUSES = frozenset(
    {ScanRunStatus.COMPLETED, ScanRunStatus.PARTIAL, ScanRunStatus.FAILED, ScanRunStatus.PAUSED}
)


class ConnectorRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"


TERMINAL_CONNECTOR_RUN_STATUSES = frozenset(
    {ConnectorRunStatus.COMPLETED, ConnectorRunStatus.FAILED, ConnectorRunStatus.PAUSED}
)


class KeywordKind(StrEnum):
    REQUIRED = "required"
    ALTERNATIVE = "alternative"
    EXCLUDED = "excluded"


class ExecutionStrategy(StrEnum):
    HTTP = "http"
    BROWSER = "browser"
    API = "api"
    FEED = "feed"
    MOCK = "mock"


class WorkerQueue(StrEnum):
    HTTP = "http"
    BROWSER = "browser"


def queue_for_strategy(strategy: ExecutionStrategy | str) -> WorkerQueue:
    """Browser connectors run on browser workers; everything else on HTTP workers."""
    return WorkerQueue.BROWSER if strategy == ExecutionStrategy.BROWSER else WorkerQueue.HTTP


class HealthStatus(StrEnum):
    UNKNOWN = "unknown"
    READY = "ready"
    DEGRADED = "degraded"
    DOWN = "down"
    DISABLED = "disabled"


class NotificationEventType(StrEnum):
    NEW_LISTING = "new_listing"
    PRICE_DROP = "price_drop"
    LISTING_UPDATED = "listing_updated"
    SEARCH_COMPLETED = "search_completed"
    SEARCH_EXPIRED = "search_expired"
    CONNECTOR_ERROR = "connector_error"
    SCAN_RECOVERY = "scan_recovery"


DEFAULT_NOTIFICATION_EVENTS: tuple[str, ...] = (
    NotificationEventType.NEW_LISTING,
    NotificationEventType.PRICE_DROP,
    NotificationEventType.SEARCH_EXPIRED,
    NotificationEventType.CONNECTOR_ERROR,
    NotificationEventType.SCAN_RECOVERY,
)


class NotificationStatus(StrEnum):
    PENDING = "pending"  # waiting for push delivery
    SENT = "sent"  # pushed to at least one device
    FAILED = "failed"  # push failed permanently or after the retry limit
    SKIPPED = "skipped"  # no push: no device, push disabled, or too old (still in the inbox)


class DevicePlatform(StrEnum):
    ANDROID = "android"
