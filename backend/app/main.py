"""FastAPI main backend application entrypoint with MongoDB lifespan management."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes.admin import router as admin_router
from .api.routes.auth import router as auth_router
from .api.routes.bookings import router as bookings_router
from .api.routes.customers import router as customers_router
from .api.routes.helper_workflows import router as helper_workflows_router
from .api.routes.notifications import router as notifications_router
from .api.routes.price_estimate import router as price_estimate_router
from .api.routes.providers import router as providers_router
from .api.routes.reviews import router as reviews_router
from .api.routes.service_categories import router as service_categories_router
from .api.routes.service_requests import router as service_requests_router
from .api.routes.system import router as system_router
from .core.config import Settings, get_cached_settings
from .db.connection import MongoDatabaseManager


def create_app(
    settings: Settings | None = None,
    db_manager: MongoDatabaseManager | None = None,
) -> FastAPI:
    """Instantiate and configure the FastAPI application with DB lifecycle."""
    app_settings = settings or get_cached_settings()
    if settings is not None:
        app_settings_override = lambda: app_settings
    else:
        app_settings_override = None

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        manager = db_manager or MongoDatabaseManager(
            uri=app_settings.mongodb_uri,
            database_name=app_settings.mongodb_database,
            server_selection_timeout_ms=app_settings.mongodb_server_selection_timeout_ms,
        )
        application.state.settings = app_settings
        application.state.mongo_manager = manager
        await manager.connect()
        try:
            yield
        finally:
            await manager.close()

    application = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        debug=app_settings.debug,
        lifespan=lifespan,
    )
    if app_settings.app_env == "development" and app_settings.cors_allowed_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=list(app_settings.cors_allowed_origins),
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Content-Type", "Accept", "Authorization"],
        )
    if app_settings_override is not None:
        application.dependency_overrides[get_cached_settings] = app_settings_override
    application.include_router(system_router)
    application.include_router(auth_router, prefix=app_settings.api_prefix)
    application.include_router(customers_router, prefix=app_settings.api_prefix)
    application.include_router(providers_router, prefix=app_settings.api_prefix)
    application.include_router(bookings_router, prefix=app_settings.api_prefix)
    application.include_router(notifications_router, prefix=app_settings.api_prefix)
    application.include_router(reviews_router, prefix=app_settings.api_prefix)
    application.include_router(service_categories_router, prefix=app_settings.api_prefix)
    application.include_router(service_requests_router, prefix=app_settings.api_prefix)
    application.include_router(helper_workflows_router, prefix=app_settings.api_prefix)
    application.include_router(price_estimate_router, prefix=app_settings.api_prefix)
    application.include_router(admin_router, prefix=app_settings.api_prefix)
    return application


app = create_app()
