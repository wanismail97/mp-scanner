"""Service health probe used by Docker health checks (not part of /api/v1)."""

from fastapi import APIRouter, Response, status
from sqlalchemy import text

from api.dependencies.db import SessionDep, ValkeyDep

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz(session: SessionDep, valkey: ValkeyDep, response: Response) -> dict[str, str]:
    checks: dict[str, str] = {}
    try:
        await session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "error"
    try:
        await valkey.ping()
        checks["valkey"] = "ok"
    except Exception:
        checks["valkey"] = "error"
    ok = all(v == "ok" for v in checks.values())
    response.status_code = status.HTTP_200_OK if ok else status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ok" if ok else "degraded", **checks}
