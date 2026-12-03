"""System service handling welcome metadata and application/database health status."""

from __future__ import annotations

from ..core.config import Settings
from ..db.connection import MongoDatabaseManager
from ..schemas.system import (
    ApplicationHealthStatus,
    DatabaseHealthStatus,
    HealthResponse,
    RootResponse,
)


class SystemService:
    """Provides service status and metadata payloads without route coupling."""

    @staticmethod
    def get_welcome(settings: Settings) -> RootResponse:
        return RootResponse(
            service=settings.app_name,
            version=settings.app_version,
            environment=settings.app_env,
            message="Intelligent Hyperlocal Workforce Allocation backend API is running.",
            health_endpoint="/health",
        )

    @staticmethod
    async def get_health(
        settings: Settings,
        db_manager: MongoDatabaseManager | None,
    ) -> HealthResponse:
        db_connected = await db_manager.ping() if db_manager is not None else False
        return HealthResponse(
            status="ok" if db_connected else "degraded",
            application=ApplicationHealthStatus(
                status="ok",
                service=settings.app_name,
                version=settings.app_version,
                environment=settings.app_env,
            ),
            database=DatabaseHealthStatus(
                status="connected" if db_connected else "unavailable",
                connected=db_connected,
            ),
            ml_integration_enabled=False,
        )
