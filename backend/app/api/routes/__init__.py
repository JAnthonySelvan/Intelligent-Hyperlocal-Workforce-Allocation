"""FastAPI endpoint route modules."""

from .service_categories import router as service_categories_router
from .service_requests import router as service_requests_router
from .system import router as system_router

__all__ = ["service_categories_router", "service_requests_router", "system_router"]
