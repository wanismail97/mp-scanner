"""FastAPI application entrypoint: `uvicorn main:app`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.errors import install_error_handlers
from api.middleware import RequestIdMiddleware
from api.routes import api_router
from api.routes.health import router as health_router
from connectors.sync import sync_connector_registry
from core.database import dispose_engine, session_scope
from core.logging import configure_logging
from core.queue import close_valkey


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging("api")
    async with session_scope() as session:
        await sync_connector_registry(session)
    yield
    await close_valkey()
    await dispose_engine()


def create_app() -> FastAPI:
    app = FastAPI(title="MP Scanner API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)
    install_error_handlers(app)
    app.include_router(health_router)
    app.include_router(api_router)
    return app


app = create_app()
