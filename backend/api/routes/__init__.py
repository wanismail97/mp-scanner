from fastapi import APIRouter

from api.routes import connectors, listings, marketplaces, notifications, searches

api_router = APIRouter(prefix="/api/v1")
for module in (searches, listings, notifications, marketplaces, connectors):
    api_router.include_router(module.router)
