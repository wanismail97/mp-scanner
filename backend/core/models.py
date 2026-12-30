"""ORM models for every table listed in blueprint section 7.1."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, ClassVar

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map: ClassVar[dict[Any, Any]] = {dict[str, Any]: JSONB, list[Any]: JSONB}


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


def _updated_at() -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


Money = Numeric(14, 2)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(String(320), unique=True)
    display_name: Mapped[str | None] = mapped_column(String(200))
    password_hash: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Telegram delivery (Phase 5): chat that receives this user's notifications.
    telegram_chat_id: Mapped[str | None] = mapped_column(String(64))
    telegram_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    platform: Mapped[str] = mapped_column(String(20))
    push_token: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str | None] = mapped_column(String(200))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()


class Marketplace(Base):
    __tablename__ = "marketplaces"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    base_url: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class Connector(Base):
    __tablename__ = "connectors"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    marketplace_id: Mapped[str] = mapped_column(
        ForeignKey("marketplaces.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    execution_strategy: Mapped[str] = mapped_column(String(20))
    capabilities: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    concurrency: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=120, server_default="120")
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    config: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    health_status: Mapped[str] = mapped_column(
        String(20), default="unknown", server_default="unknown"
    )
    health_details: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    last_health_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class SearchProfile(Base):
    __tablename__ = "search_profiles"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    price_min: Mapped[Decimal | None] = mapped_column(Money)
    price_max: Mapped[Decimal | None] = mapped_column(Money)
    currency: Mapped[str] = mapped_column(String(3), default="MYR", server_default="MYR")
    # Search areas (any of them); empty = anywhere.
    locations_json: Mapped[list[Any]] = mapped_column(default=list, server_default="[]")
    condition_json: Mapped[list[Any]] = mapped_column(default=list, server_default="[]")
    notification_json: Mapped[list[Any]] = mapped_column(default=list, server_default="[]")
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft")
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()

    keywords: Mapped[list["SearchKeyword"]] = relationship(
        back_populates="search_profile",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="SearchKeyword.position",
    )
    marketplaces: Mapped[list["SearchMarketplace"]] = relationship(
        back_populates="search_profile", cascade="all, delete-orphan", lazy="selectin"
    )
    schedules: Mapped[list["ScanSchedule"]] = relationship(
        back_populates="search_profile",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="ScanSchedule.created_at",
    )


class SearchKeyword(Base):
    __tablename__ = "search_keywords"

    id: Mapped[uuid.UUID] = _uuid_pk()
    search_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("search_profiles.id", ondelete="CASCADE"), index=True
    )
    keyword: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20))
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    search_profile: Mapped[SearchProfile] = relationship(back_populates="keywords")


class SearchMarketplace(Base):
    __tablename__ = "search_marketplaces"
    __table_args__ = (UniqueConstraint("search_profile_id", "marketplace_id"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    search_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("search_profiles.id", ondelete="CASCADE"), index=True
    )
    marketplace_id: Mapped[str] = mapped_column(ForeignKey("marketplaces.id", ondelete="CASCADE"))

    search_profile: Mapped[SearchProfile] = relationship(back_populates="marketplaces")


class ScanSchedule(Base):
    __tablename__ = "scan_schedules"
    __table_args__ = (
        Index(
            "ix_scan_schedules_due",
            "next_run_at",
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    search_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("search_profiles.id", ondelete="CASCADE"), index=True
    )
    interval_seconds: Mapped[int] = mapped_column(Integer)
    duration_seconds: Mapped[int | None] = mapped_column(Integer)  # NULL = until manually stopped
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft")
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()

    search_profile: Mapped[SearchProfile] = relationship(back_populates="schedules")


class ScanRun(Base):
    __tablename__ = "scan_runs"

    id: Mapped[uuid.UUID] = _uuid_pk()
    scan_schedule_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("scan_schedules.id", ondelete="CASCADE"), index=True
    )
    search_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("search_profiles.id", ondelete="CASCADE"), index=True
    )
    slot_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    listings_found: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    new_matches: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)

    connectors: Mapped[list["ScanRunConnector"]] = relationship(
        back_populates="scan_run", cascade="all, delete-orphan", lazy="selectin"
    )


class ScanRunConnector(Base):
    __tablename__ = "scan_run_connectors"
    __table_args__ = (UniqueConstraint("scan_run_id", "connector_id"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    scan_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("scan_runs.id", ondelete="CASCADE"), index=True
    )
    connector_id: Mapped[str] = mapped_column(ForeignKey("connectors.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20), index=True)
    attempt: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    listings_found: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    new_matches: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    enqueued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)

    scan_run: Mapped[ScanRun] = relationship(back_populates="connectors")


class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = (
        Index(
            "uq_listings_marketplace_external_id",
            "marketplace_id",
            "external_listing_id",
            unique=True,
            postgresql_where=text("external_listing_id IS NOT NULL"),
        ),
        Index("ix_listings_canonical_url", "canonical_url"),
        Index("ix_listings_fingerprint", "fingerprint"),
        Index("ix_listings_first_seen_at", "first_seen_at"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    marketplace_id: Mapped[str] = mapped_column(ForeignKey("marketplaces.id", ondelete="CASCADE"))
    external_listing_id: Mapped[str | None] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal | None] = mapped_column(Money)
    currency: Mapped[str] = mapped_column(String(3))
    condition: Mapped[str | None] = mapped_column(String(20))
    location_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    canonical_url: Mapped[str | None] = mapped_column(Text)
    seller_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    fingerprint: Mapped[str] = mapped_column(String(64))
    content_hash: Mapped[str] = mapped_column(String(64))
    source_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")

    images: Mapped[list["ListingImage"]] = relationship(
        back_populates="listing",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="ListingImage.position",
    )


class ListingImage(Base):
    __tablename__ = "listing_images"
    __table_args__ = (UniqueConstraint("listing_id", "url"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    listing_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("listings.id", ondelete="CASCADE"), index=True
    )
    url: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = _created_at()

    listing: Mapped[Listing] = relationship(back_populates="images")


class ListingPrice(Base):
    __tablename__ = "listing_prices"

    id: Mapped[uuid.UUID] = _uuid_pk()
    listing_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("listings.id", ondelete="CASCADE"), index=True
    )
    price: Mapped[Decimal] = mapped_column(Money)
    currency: Mapped[str] = mapped_column(String(3))
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    scan_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("scan_runs.id", ondelete="SET NULL")
    )


class ListingMatch(Base):
    __tablename__ = "listing_matches"
    __table_args__ = (
        UniqueConstraint("listing_id", "search_profile_id"),
        Index("ix_listing_matches_profile_first", "search_profile_id", "first_matched_at"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    listing_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("listings.id", ondelete="CASCADE"), index=True
    )
    search_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("search_profiles.id", ondelete="CASCADE")
    )
    scan_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("scan_runs.id", ondelete="SET NULL")
    )
    deal_score: Mapped[int] = mapped_column(Integer)
    # Price and content as last seen by this profile, so price-drop / updated events are
    # computed per profile even when another profile's scan observed the change first.
    last_price: Mapped[Decimal | None] = mapped_column(Money)
    last_content_hash: Mapped[str | None] = mapped_column(String(64))
    score_breakdown: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    # How the score was computed, e.g. the market median used for the price component.
    score_details: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    first_matched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_matched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_created", "user_id", "created_at"),
        Index(
            "ix_notifications_pending",
            "created_at",
            postgresql_where=text("status = 'pending'"),
        ),
        Index(
            "ix_notifications_telegram_pending",
            "created_at",
            postgresql_where=text("telegram_status = 'pending'"),
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    search_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("search_profiles.id", ondelete="CASCADE")
    )
    listing_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("listings.id", ondelete="CASCADE")
    )
    scan_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("scan_runs.id", ondelete="SET NULL")
    )
    event_type: Mapped[str] = mapped_column(String(40))
    event_key: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(Text)
    body: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending")
    delivery_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Telegram delivery state, independent of push (`status`). NULL = Telegram not configured.
    telegram_status: Mapped[str | None] = mapped_column(String(20))
    telegram_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = _created_at()
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Watchlist(Base):
    __tablename__ = "watchlists"
    __table_args__ = (UniqueConstraint("user_id", "listing_id"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()


class SearchTemplate(Base):
    """Reusable search settings (Phase 5). `criteria` holds SearchCreate fields minus `name`."""

    __tablename__ = "search_templates"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    criteria: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class ConnectorSession(Base):
    __tablename__ = "connector_sessions"

    id: Mapped[uuid.UUID] = _uuid_pk()
    connector_id: Mapped[str] = mapped_column(
        ForeignKey("connectors.id", ondelete="CASCADE"), index=True
    )
    label: Mapped[str] = mapped_column(String(80), default="", server_default="")
    # active | expired | session_required | blocked | unreadable. Only active sessions are used.
    status: Mapped[str] = mapped_column(String(20), default="active", server_default="active")
    session_metadata: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    use_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class AppSetting(Base):
    """System-wide settings edited in the UI (key -> JSON value)."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[datetime] = _updated_at()


class ScanError(Base):
    __tablename__ = "scan_errors"

    id: Mapped[uuid.UUID] = _uuid_pk()
    scan_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("scan_runs.id", ondelete="CASCADE"), index=True
    )
    connector_id: Mapped[str | None] = mapped_column(
        ForeignKey("connectors.id", ondelete="SET NULL")
    )
    attempt: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_type: Mapped[str] = mapped_column(String(100))
    message: Mapped[str] = mapped_column(Text)
    details: Mapped[dict[str, Any]] = mapped_column(default=dict, server_default="{}")
    retryable: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    created_at: Mapped[datetime] = _created_at()
