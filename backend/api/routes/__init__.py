from fastapi import APIRouter, Depends

from api.dependencies.user import get_current_user
from api.routes import (
    auth,
    connectors,
    devices,
    listings,
    marketplaces,
    notifications,
    runs,
    searches,
    settings,
    templates,
    watchlist,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)

# Every other endpoint requires an authenticated user.
_protected = [Depends(get_current_user)]
for module in (
    settings,
    searches,
    templates,
    runs,
    listings,
    watchlist,
    notifications,
    devices,
    marketplaces,
    connectors,
):
    api_router.include_router(module.router, dependencies=_protected)
