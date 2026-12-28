from fastapi import APIRouter
from sqlalchemy import select

from api.dependencies.db import SessionDep
from api.schemas.connectors import MarketplaceOut, MarketplaceUpdate
from core.errors import NotFound
from core.logging import get_logger
from core.models import Marketplace

router = APIRouter(prefix="/marketplaces", tags=["marketplaces"])
log = get_logger(__name__)


@router.get("", response_model=list[MarketplaceOut])
async def list_marketplaces(session: SessionDep) -> list[MarketplaceOut]:
    rows = (await session.scalars(select(Marketplace).order_by(Marketplace.id))).all()
    return [MarketplaceOut.model_validate(m) for m in rows]


@router.patch("/{marketplace_id}", response_model=MarketplaceOut)
async def update_marketplace(
    marketplace_id: str, body: MarketplaceUpdate, session: SessionDep
) -> MarketplaceOut:
    marketplace = await session.get(Marketplace, marketplace_id)
    if marketplace is None:
        raise NotFound("Marketplace not found")
    marketplace.enabled = body.enabled
    await session.commit()
    await session.refresh(marketplace)
    log.info("marketplace_updated", marketplace_id=marketplace_id, enabled=body.enabled)
    return MarketplaceOut.model_validate(marketplace)
