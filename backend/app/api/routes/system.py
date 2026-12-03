"""System HTTP endpoints (welcome and health)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse

from ...core.config import Settings, get_cached_settings
from ...schemas.system import HealthResponse, RootResponse
from ...services.system_service import SystemService

router = APIRouter(tags=["System"])


@router.get("/", response_model=RootResponse, summary="Backend welcome response")
def read_root(settings: Settings = Depends(get_cached_settings)) -> RootResponse:
    return SystemService.get_welcome(settings)


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Application and database health check",
)
async def read_health(
    request: Request,
    settings: Settings = Depends(get_cached_settings),
) -> JSONResponse | HealthResponse:
    db_manager = getattr(request.app.state, "mongo_manager", None)
    health = await SystemService.get_health(settings, db_manager)
    if not health.database.connected:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=health.model_dump(),
        )
    return health
