import uuid

from fastapi import APIRouter
from sqlalchemy import func, select, update

from api.dependencies.db import SessionDep
from api.dependencies.pagination import PaginationDep
from api.dependencies.user import CurrentUser
from api.schemas.common import Page
from api.schemas.notifications import NotificationOut, ReadAllOut
from core.enums import NotificationEventType
from core.errors import NotFound
from core.models import Notification

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=Page[NotificationOut])
async def notification_inbox(
    session: SessionDep,
    user: CurrentUser,
    paging: PaginationDep,
    event_type: NotificationEventType | None = None,
    unread_only: bool = False,
) -> Page[NotificationOut]:
    query = select(Notification).where(Notification.user_id == user.id)
    if event_type is not None:
        query = query.where(Notification.event_type == event_type.value)
    if unread_only:
        query = query.where(Notification.read_at.is_(None))
    total = await session.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = (
        await session.scalars(
            query.order_by(Notification.created_at.desc(), Notification.id)
            .offset(paging.offset)
            .limit(paging.page_size)
        )
    ).all()
    return Page(
        items=[NotificationOut.model_validate(r) for r in rows],
        page=paging.page,
        page_size=paging.page_size,
        total=total,
    )


@router.post("/{notification_id}/read", response_model=NotificationOut)
async def mark_read(
    notification_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> NotificationOut:
    """Mark one notification as read. Idempotent: keeps the first read time."""
    row = await session.scalar(
        select(Notification).where(
            Notification.id == notification_id, Notification.user_id == user.id
        )
    )
    if row is None:
        raise NotFound("Notification not found")
    if row.read_at is None:
        row.read_at = await session.scalar(select(func.now()))
        await session.commit()
    return NotificationOut.model_validate(row)


@router.post("/read-all", response_model=ReadAllOut)
async def mark_all_read(session: SessionDep, user: CurrentUser) -> ReadAllOut:
    result = await session.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=func.now())
    )
    await session.commit()
    return ReadAllOut(updated=getattr(result, "rowcount", 0) or 0)
