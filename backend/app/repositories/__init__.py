"""Asynchronous MongoDB repositories for the FastAPI backend."""

from .base import (
    BaseRepository,
    DatabaseOperationError,
    DuplicateKeyRepositoryError,
    InvalidIdentifierError,
    RepositoryError,
    to_object_id,
)
from .booking_repository import BookingCreateRecord, BookingRepository
from .helper_application_repository import HelperApplicationRepository
from .helper_profile_repository import HelperProfileRepository, NearbyHelperCandidate
from .helper_requirement_repository import (
    HelperRequirementRepository,
    NearbyHelperRequirementItem,
)
from .notification_repository import NotificationRepository
from .review_repository import ReviewRepository
from .service_category_repository import ServiceCategoryRepository
from .service_provider_profile_repository import (
    NearbyProviderCandidate,
    ServiceProviderProfileRepository,
)
from .service_request_repository import ServiceRequestRepository
from .user_repository import UserCreateRecord, UserRepository

__all__ = [
    "BaseRepository",
    "BookingCreateRecord",
    "BookingRepository",
    "DatabaseOperationError",
    "DuplicateKeyRepositoryError",
    "HelperApplicationRepository",
    "HelperProfileRepository",
    "HelperRequirementRepository",
    "InvalidIdentifierError",
    "NearbyHelperCandidate",
    "NearbyHelperRequirementItem",
    "NearbyProviderCandidate",
    "NotificationRepository",
    "RepositoryError",
    "ReviewRepository",
    "ServiceCategoryRepository",
    "ServiceProviderProfileRepository",
    "ServiceRequestRepository",
    "UserCreateRecord",
    "UserRepository",
    "to_object_id",
]
