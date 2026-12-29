import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import func, select

from api.dependencies.db import SessionDep, ValkeyDep
from api.dependencies.pagination import PaginationDep
from api.dependencies.user import CurrentUser
from api.schemas.common import Page
from api.schemas.searches import (
    LocationIn,
    ScanRunOut,
    ScheduleOut,
    SearchCreate,
    SearchOut,
    SearchUpdate,
)
from core.enums import KeywordKind
from core.models import ScanRun, SearchProfile
from modules.searches import service
from modules.searches.service import SearchInput, schedule_of

router = APIRouter(prefix="/searches", tags=["searches"])


def to_out(p: SearchProfile) -> SearchOut:
    sched = schedule_of(p)

    def kws(kind: KeywordKind) -> list[str]:
        return [k.keyword for k in p.keywords if k.kind == kind]

    locations = [LocationIn.model_validate(loc) for loc in p.locations_json or []]

    return SearchOut(
        id=p.id,
        name=p.name,
        keywords=kws(KeywordKind.ALTERNATIVE),
        required_keywords=kws(KeywordKind.REQUIRED),
        exclude_keywords=kws(KeywordKind.EXCLUDED),
        price_min=p.price_min,
        price_max=p.price_max,
        currency=p.currency,
        locations=locations,
        location=locations[0] if locations else None,
        condition=list(p.condition_json or []),
        marketplaces=[m.marketplace_id for m in p.marketplaces],
        notifications=list(p.notification_json or []),
        status=p.status,
        schedule=ScheduleOut(
            interval_seconds=sched.interval_seconds,
            duration_seconds=sched.duration_seconds,
            starts_at=sched.starts_at,
            ends_at=sched.ends_at,
            next_run_at=sched.next_run_at,
            last_run_at=sched.last_run_at,
            status=sched.status,
        ),
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def _input(body: SearchCreate | SearchUpdate) -> SearchInput:
    data = body.model_dump(mode="python", exclude={"location", "locations"})
    fields = set(body.model_fields_set) - {"location"}
    areas = body.locations if isinstance(body, SearchCreate) else body.locations_update()
    locations = None
    if areas is not None:
        locations = [loc.model_dump(mode="json", exclude_none=True) for loc in areas]
        fields.add("locations")
    else:
        fields.discard("locations")
    notifications = (
        [n.value for n in body.notifications] if body.notifications is not None else None
    )
    data["notifications"] = notifications
    return SearchInput(**data, locations=locations, fields_set=frozenset(fields))


async def _reload(session: SessionDep, user: CurrentUser, search_id: uuid.UUID) -> SearchOut:
    session.expunge_all()
    return to_out(await service.get_search(session, user.id, search_id))


@router.post("", response_model=SearchOut, status_code=status.HTTP_201_CREATED)
async def create_search(body: SearchCreate, session: SessionDep, user: CurrentUser) -> SearchOut:
    profile = await service.create_search(session, user.id, _input(body))
    await session.commit()
    return await _reload(session, user, profile.id)


@router.get("", response_model=Page[SearchOut])
async def list_searches(
    session: SessionDep, user: CurrentUser, paging: PaginationDep, status: str | None = None
) -> Page[SearchOut]:
    query = select(SearchProfile).where(SearchProfile.user_id == user.id)
    if status:
        query = query.where(SearchProfile.status == status)
    total = await session.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = (
        await session.scalars(
            query.order_by(SearchProfile.created_at.desc())
            .offset(paging.offset)
            .limit(paging.page_size)
        )
    ).all()
    return Page(
        items=[to_out(p) for p in rows], page=paging.page, page_size=paging.page_size, total=total
    )


@router.get("/{search_id}", response_model=SearchOut)
async def get_search(search_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> SearchOut:
    return to_out(await service.get_search(session, user.id, search_id))


@router.patch("/{search_id}", response_model=SearchOut)
async def update_search(
    search_id: uuid.UUID, body: SearchUpdate, session: SessionDep, user: CurrentUser
) -> SearchOut:
    await service.update_search(session, user.id, search_id, _input(body))
    await session.commit()
    return await _reload(session, user, search_id)


@router.delete("/{search_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_search(
    search_id: uuid.UUID, session: SessionDep, valkey: ValkeyDep, user: CurrentUser
) -> Response:
    await service.delete_search(session, valkey, user.id, search_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{search_id}/start", response_model=SearchOut)
async def start_search(search_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> SearchOut:
    await service.start_search(session, user.id, search_id)
    await session.commit()
    return await _reload(session, user, search_id)


@router.post("/{search_id}/pause", response_model=SearchOut)
async def pause_search(
    search_id: uuid.UUID, session: SessionDep, valkey: ValkeyDep, user: CurrentUser
) -> SearchOut:
    await service.pause_search(session, valkey, user.id, search_id)
    await session.commit()
    return await _reload(session, user, search_id)


@router.post("/{search_id}/resume", response_model=SearchOut)
async def resume_search(search_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> SearchOut:
    await service.resume_search(session, user.id, search_id)
    await session.commit()
    return await _reload(session, user, search_id)


@router.get("/{search_id}/runs", response_model=Page[ScanRunOut])
async def list_runs(
    search_id: uuid.UUID, session: SessionDep, user: CurrentUser, paging: PaginationDep
) -> Page[ScanRunOut]:
    await service.get_search(session, user.id, search_id)
    base = select(ScanRun).where(ScanRun.search_profile_id == search_id)
    total = await session.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = (
        await session.scalars(
            base.order_by(ScanRun.slot_at.desc()).offset(paging.offset).limit(paging.page_size)
        )
    ).all()
    return Page(
        items=[ScanRunOut.model_validate(r) for r in rows],
        page=paging.page,
        page_size=paging.page_size,
        total=total,
    )
