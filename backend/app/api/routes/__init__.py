"""FastAPI endpoint route modules."""

from .admin import router as admin_router
from .auth import router as auth_router
from .bookings import router as bookings_router
from .customers import router as customers_router
from .helper_workflows import router as helper_workflows_router
from .notifications import router as notifications_router
from .price_estimate import router as price_estimate_router
from .providers import router as providers_router
from .reviews import router as reviews_router
from .service_categories import router as service_categories_router
from .service_requests import router as service_requests_router
from .system import router as system_router

__all__ = [
    "admin_router",
    "auth_router",
    "bookings_router",
    "customers_router",
    "helper_workflows_router",
    "notifications_router",
    "price_estimate_router",
    "providers_router",
    "reviews_router",
    "service_categories_router",
    "service_requests_router",
    "system_router",
]
