"""Scan history across all of the user's searches."""

import uuid

from fastapi import APIRouter
from sqlalchemy import func, select

from api.dependencies.db import SessionDep
from api.dependencies.pagination import PaginationDep
from api.dependencies.user import CurrentUser
from api.schemas.common import Page
from api.schemas.searches import ScanRunHistoryOut, ScanRunOut
from core.enums import ScanRunStatus
from core.models import ScanRun, SearchProfile

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("", response_model=Page[ScanRunHistoryOut])
async def scan_history(
    session: SessionDep,
    user: CurrentUser,
    paging: PaginationDep,
    search_id: uuid.UUID | None = None,
    status: ScanRunStatus | None = None,
) -> Page[ScanRunHistoryOut]:
    query = (
        select(ScanRun, SearchProfile.name)
        .join(SearchProfile, SearchProfile.id == ScanRun.search_profile_id)
        .where(SearchProfile.user_id == user.id)
    )
    if search_id is not None:
        query = query.where(ScanRun.search_profile_id == search_id)
    if status is not None:
        query = query.where(ScanRun.status == status.value)
    total = await session.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = (
        await session.execute(
            query.order_by(ScanRun.slot_at.desc()).offset(paging.offset).limit(paging.page_size)
        )
    ).all()
    items = [
        ScanRunHistoryOut(
            **ScanRunOut.model_validate(run).model_dump(),
            search_id=run.search_profile_id,
            search_name=name,
        )
        for run, name in rows
    ]
    return Page(items=items, page=paging.page, page_size=paging.page_size, total=total)
