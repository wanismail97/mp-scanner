"""Search templates (Phase 5): reusable search settings to start new searches from."""

import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from api.dependencies.db import SessionDep
from api.dependencies.user import CurrentUser
from api.routes.searches import to_out
from api.schemas.searches import (
    SearchCriteriaIn,
    TemplateFromSearchIn,
    TemplateIn,
    TemplateOut,
    TemplateUpdate,
)
from core.errors import Conflict, NotFound
from core.models import SearchTemplate
from modules.searches import service

router = APIRouter(tags=["templates"])


def _out(t: SearchTemplate) -> TemplateOut:
    return TemplateOut(
        id=t.id,
        name=t.name,
        criteria=SearchCriteriaIn.model_validate(t.criteria),
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


def _stored(criteria: SearchCriteriaIn) -> dict[str, object]:
    return criteria.model_dump(mode="json")


async def _get(session: SessionDep, user: CurrentUser, template_id: uuid.UUID) -> SearchTemplate:
    template = await session.get(SearchTemplate, template_id)
    if template is None or template.user_id != user.id:
        raise NotFound("Template not found")
    return template


async def _save(session: SessionDep, template: SearchTemplate) -> TemplateOut:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise Conflict("A template with this name already exists") from exc
    await session.refresh(template)
    return _out(template)


@router.get("/templates", response_model=list[TemplateOut])
async def list_templates(session: SessionDep, user: CurrentUser) -> list[TemplateOut]:
    rows = await session.scalars(
        select(SearchTemplate)
        .where(SearchTemplate.user_id == user.id)
        .order_by(SearchTemplate.name)
    )
    return [_out(t) for t in rows]


@router.post("/templates", response_model=TemplateOut, status_code=status.HTTP_201_CREATED)
async def create_template(body: TemplateIn, session: SessionDep, user: CurrentUser) -> TemplateOut:
    template = SearchTemplate(user_id=user.id, name=body.name, criteria=_stored(body.criteria))
    session.add(template)
    return await _save(session, template)


@router.post(
    "/searches/{search_id}/template",
    response_model=TemplateOut,
    status_code=status.HTTP_201_CREATED,
)
async def template_from_search(
    search_id: uuid.UUID, body: TemplateFromSearchIn, session: SessionDep, user: CurrentUser
) -> TemplateOut:
    """Save an existing search's settings as a template."""
    search = to_out(await service.get_search(session, user.id, search_id))
    criteria = SearchCriteriaIn(
        keywords=search.keywords,
        required_keywords=search.required_keywords,
        exclude_keywords=search.exclude_keywords,
        price_min=search.price_min,
        price_max=search.price_max,
        currency=search.currency,
        locations=search.locations,
        condition=search.condition,
        marketplaces=search.marketplaces,
        interval_seconds=search.schedule.interval_seconds,
        duration_seconds=search.schedule.duration_seconds,
        notifications=search.notifications,
    )
    template = SearchTemplate(user_id=user.id, name=body.name, criteria=_stored(criteria))
    session.add(template)
    return await _save(session, template)


@router.patch("/templates/{template_id}", response_model=TemplateOut)
async def update_template(
    template_id: uuid.UUID, body: TemplateUpdate, session: SessionDep, user: CurrentUser
) -> TemplateOut:
    template = await _get(session, user, template_id)
    if body.name is not None:
        template.name = body.name
    if body.criteria is not None:
        template.criteria = _stored(body.criteria)
    return await _save(session, template)


@router.delete("/templates/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> Response:
    template = await _get(session, user, template_id)
    await session.delete(template)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
