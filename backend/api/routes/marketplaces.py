from fastapi import APIRouter
from sqlalchemy import select

from api.dependencies.db import SessionDep
from api.schemas.connectors import MarketplaceOut
from core.models import Marketplace

router = APIRouter(prefix="/marketplaces", tags=["marketplaces"])


@router.get("", response_model=list[MarketplaceOut])
async def list_marketplaces(session: SessionDep) -> list[MarketplaceOut]:
    rows = (await session.scalars(select(Marketplace).order_by(Marketplace.id))).all()
    return [MarketplaceOut.model_validate(m) for m in rows]
