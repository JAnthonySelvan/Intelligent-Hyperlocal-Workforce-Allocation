"""Privacy-safe Customer -> Service Provider discovery service (pre-Model 2)."""

from __future__ import annotations

import logging
from typing import cast

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field

from ..repositories.base import InvalidIdentifierError, RepositoryError
from ..repositories.service_category_repository import ServiceCategoryRepository
from ..repositories.service_provider_profile_repository import (
    NearbyProviderCandidate,
    ServiceProviderProfileRepository,
)
from ..repositories.service_request_repository import ServiceRequestRepository
from ..repositories.user_repository import UserRepository
from ..schemas.service_request import ServiceRequestResponse
from ..schemas.user import PyObjectIdStr, UserResponse
from ..schemas.worker_common import (
    SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL,
    LocationZone,
    ServiceProviderCategoryKey,
    VerificationStatus,
)

logger = logging.getLogger(__name__)

_UNRESOLVED_ML_STATUSES: frozenset[str] = frozenset(
    {"ambiguous", "potential_multi_service", "out_of_scope"}
)


class ProviderDiscoveryServiceError(RuntimeError):
    """Base exception for customer-to-provider discovery failures."""


class DiscoveryAuthorizationError(ProviderDiscoveryServiceError):
    """Raised when customer identity or service request ownership fails."""


class ServiceRequestNotFoundError(ProviderDiscoveryServiceError):
    """Raised when the target service request does not exist or is soft-deleted."""


class InvalidDiscoveryRequestError(ProviderDiscoveryServiceError, ValueError):
    """Raised when the request ID format, query parameters, or workflow is invalid."""


class RequestNotEligibleForDiscoveryError(ProviderDiscoveryServiceError):
    """Raised when a service request needs clarification or is not in open matching state."""


class DiscoveryDatabaseError(ProviderDiscoveryServiceError):
    """Raised when reading discovery data from MongoDB fails unexpectedly."""


class DiscoveredProviderItem(BaseModel):
    """Privacy-safe provider profile summary exposed to the requesting customer.

    Deliberately excludes phone numbers, email addresses, password hashes, exact
    coordinates, and unimplemented Model 2 recommendation/ranking scores.
    """

    model_config = ConfigDict(extra="forbid")

    provider_id: PyObjectIdStr
    profile_id: PyObjectIdStr
    display_name: str
    primary_category_key: ServiceProviderCategoryKey
    category_keys: list[ServiceProviderCategoryKey]
    relevant_skills: list[str]
    bio: str | None = None
    experience_years: float = Field(..., ge=0.0, le=50.0)
    verification_status: VerificationStatus
    city: str
    locality: str | None = None
    location_zone: LocationZone
    service_radius_km: float = Field(..., ge=1.0, le=100.0)
    distance_km: float = Field(..., ge=0.0, le=100.0)
    is_available: bool
    remaining_capacity: int = Field(..., ge=1, le=50)
    completed_jobs_count: int = Field(..., ge=0)
    rating_average: float | None = Field(default=None, ge=1.0, le=5.0)
    rating_count: int = Field(..., ge=0)


class ProviderDiscoveryResult(BaseModel):
    """Typed response returned by customer-to-provider discovery."""

    model_config = ConfigDict(extra="forbid")

    service_request_id: PyObjectIdStr
    canonical_category_key: ServiceProviderCategoryKey
    selected_service_category: str
    matching_provider_count: int = Field(..., ge=0)
    providers: list[DiscoveredProviderItem]


class ProviderDiscoveryService:
    """Retrieves verified, nearby, available providers for an open c2p service request."""

    def __init__(
        self,
        *,
        user_repository: UserRepository,
        service_category_repository: ServiceCategoryRepository,
        service_request_repository: ServiceRequestRepository,
        service_provider_profile_repository: ServiceProviderProfileRepository,
    ) -> None:
        self._users = user_repository
        self._categories = service_category_repository
        self._requests = service_request_repository
        self._provider_profiles = service_provider_profile_repository

    async def _validate_customer(self, customer_id: str | ObjectId) -> UserResponse:
        if isinstance(customer_id, ObjectId):
            normalized_id: str | ObjectId = customer_id
        elif isinstance(customer_id, str) and customer_id.strip():
            normalized_id = customer_id.strip()
        else:
            raise DiscoveryAuthorizationError("Authenticated customer identifier is required.")

        try:
            user = await self._users.find_by_id(normalized_id, include_deleted=False)
        except InvalidIdentifierError as exc:
            raise DiscoveryAuthorizationError("Invalid authenticated customer identifier.") from exc
        except RepositoryError as exc:
            raise DiscoveryDatabaseError("Failed to verify authenticated customer account.") from exc

        if user is None:
            raise DiscoveryAuthorizationError("Authenticated customer account was not found.")
        if user.role != "customer":
            raise DiscoveryAuthorizationError(
                "Only customer accounts may discover providers for a service request."
            )
        if user.account_status != "active" or user.deleted_at is not None:
            raise DiscoveryAuthorizationError("Customer account is not active.")
        return user

    async def _fetch_owned_c2p_request(
        self,
        *,
        request_id: str | ObjectId,
        customer_id: str,
    ) -> ServiceRequestResponse:
        try:
            service_request = await self._requests.find_by_id(request_id, include_deleted=False)
        except InvalidIdentifierError as exc:
            raise InvalidDiscoveryRequestError("Invalid service request identifier.") from exc
        except RepositoryError as exc:
            raise DiscoveryDatabaseError("Failed to retrieve service request.") from exc

        if service_request is None:
            raise ServiceRequestNotFoundError("Service request was not found.")
        if service_request.requester_id != customer_id:
            raise DiscoveryAuthorizationError(
                "You are not authorized to access providers for this service request."
            )
        if service_request.workflow_type != "customer_to_provider":
            raise InvalidDiscoveryRequestError(
                "Provider discovery only supports 'customer_to_provider' service requests."
            )
        return service_request

    async def _ensure_request_eligible(
        self,
        service_request: ServiceRequestResponse,
    ) -> tuple[ServiceProviderCategoryKey, str]:
        if service_request.ml_classification is not None:
            ml = service_request.ml_classification
            if (
                ml.needs_clarification
                or ml.status in _UNRESOLVED_ML_STATUSES
                or ml.predicted_category in {"Out-of-Scope", "Helper"}
            ):
                raise RequestNotEligibleForDiscoveryError(
                    "Service request requires clarification before matching providers."
                )

        if service_request.status != "open":
            raise RequestNotEligibleForDiscoveryError(
                f"Service request in status '{service_request.status}' is not open for provider matching."
            )

        raw_key = service_request.canonical_category_key
        if raw_key is None or raw_key not in SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL:
            raise RequestNotEligibleForDiscoveryError(
                "Service request lacks a valid canonical provider category."
            )
        category_key = cast(ServiceProviderCategoryKey, raw_key)

        try:
            category = await self._categories.find_by_canonical_key(
                category_key,
                active_only=True,
            )
        except RepositoryError as exc:
            raise DiscoveryDatabaseError("Failed to verify service category eligibility.") from exc

        if (
            category is None
            or not category.is_active
            or category.worker_type != "service_provider"
            or "customer_to_provider" not in category.supported_workflows
        ):
            raise RequestNotEligibleForDiscoveryError(
                f"Service category '{category_key}' is not active for customer_to_provider matching."
            )
        return category_key, category.display_name

    @staticmethod
    def _is_candidate_profile_eligible(
        candidate: NearbyProviderCandidate,
        *,
        category_key: ServiceProviderCategoryKey,
        max_distance_km: float,
    ) -> bool:
        return (
            category_key in candidate.category_keys
            and candidate.verification_status == "verified"
            and candidate.is_available is True
            and candidate.current_workload < candidate.max_active_workload
            and candidate.distance_km <= candidate.service_radius_km
            and candidate.distance_km <= max_distance_km
        )

    async def discover_providers_for_request(
        self,
        *,
        request_id: str | ObjectId,
        customer_id: str | ObjectId,
        max_distance_km: float = 25.0,
        limit: int = 20,
    ) -> ProviderDiscoveryResult:
        """Retrieve nearby, eligible, privacy-safe providers for a customer's open request."""
        if isinstance(max_distance_km, bool) or max_distance_km <= 0.0 or max_distance_km > 100.0:
            raise InvalidDiscoveryRequestError("max_distance_km must be > 0.0 and <= 100.0.")
        if isinstance(limit, bool) or limit < 1 or limit > 50:
            raise InvalidDiscoveryRequestError("limit must be between 1 and 50.")

        customer = await self._validate_customer(customer_id)
        service_request = await self._fetch_owned_c2p_request(
            request_id=request_id,
            customer_id=customer.id,
        )
        category_key, display_category = await self._ensure_request_eligible(service_request)

        longitude, latitude = service_request.location.coordinates
        try:
            candidates = await self._provider_profiles.find_nearby_available_providers(
                category_key=category_key,
                longitude=longitude,
                latitude=latitude,
                max_distance_km=max_distance_km,
                verification_status="verified",
                available_only=True,
                limit=limit,
            )
        except ValueError as exc:
            raise InvalidDiscoveryRequestError(
                "Invalid geospatial search parameters for service request."
            ) from exc
        except RepositoryError as exc:
            raise DiscoveryDatabaseError("Failed to query nearby service providers.") from exc

        discovered: list[DiscoveredProviderItem] = []
        for candidate in candidates:
            if not self._is_candidate_profile_eligible(
                candidate,
                category_key=category_key,
                max_distance_km=max_distance_km,
            ):
                continue

            try:
                provider_user = await self._users.find_by_id(
                    candidate.user_id,
                    include_deleted=False,
                )
            except RepositoryError as exc:
                raise DiscoveryDatabaseError("Failed to verify matched provider account.") from exc

            if (
                provider_user is None
                or provider_user.role != "provider"
                or provider_user.account_status != "active"
                or provider_user.deleted_at is not None
            ):
                continue

            discovered.append(
                DiscoveredProviderItem(
                    provider_id=candidate.user_id,
                    profile_id=candidate.id,
                    display_name=provider_user.full_name,
                    primary_category_key=candidate.primary_category_key,
                    category_keys=candidate.category_keys,
                    relevant_skills=candidate.skills,
                    bio=candidate.bio,
                    experience_years=candidate.experience_years,
                    verification_status=candidate.verification_status,
                    city=candidate.city,
                    locality=candidate.locality,
                    location_zone=candidate.location_zone,
                    service_radius_km=candidate.service_radius_km,
                    distance_km=candidate.distance_km,
                    is_available=candidate.is_available,
                    remaining_capacity=candidate.max_active_workload - candidate.current_workload,
                    completed_jobs_count=candidate.completed_jobs_count,
                    rating_average=candidate.rating_average,
                    rating_count=candidate.rating_count,
                )
            )

        return ProviderDiscoveryResult(
            service_request_id=service_request.id,
            canonical_category_key=category_key,
            selected_service_category=display_category,
            matching_provider_count=len(discovered),
            providers=discovered,
        )
