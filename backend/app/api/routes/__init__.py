"""FastAPI endpoint route modules."""

from .service_requests import router as service_requests_router
from .system import router as system_router

__all__ = ["service_requests_router", "system_router"]
