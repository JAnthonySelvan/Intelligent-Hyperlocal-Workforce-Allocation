"""Service layer for Service Provider Dashboard profile, availability, and metrics."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field

from ..repositories.base import RepositoryError
from ..repositories.booking_repository import BookingRepository
from ..repositories.service_category_repository import ServiceCategoryRepository
from ..repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ..schemas.service_provider_profile import (
    ServiceProviderProfileResponse,
    ServiceProviderProfileUpdateRequest,
)
from ..schemas.worker_common import VerificationStatus

logger = logging.getLogger(__name__)


class ProviderDashboardServiceError(RuntimeError):
    """Base error raised in ProviderDashboardService."""


class ProviderDashboardDatabaseError(ProviderDashboardServiceError):
    """Raised when provider profile or dashboard queries fail in MongoDB."""


class ProviderProfileNotFoundError(ProviderDashboardServiceError):
    """Raised when the authenticated provider does not have an active profile."""


class ProviderProfileValidationError(ProviderDashboardServiceError, ValueError):
    """Raised when provider category updates reference unknown or inactive categories."""


class ProviderAvailabilityUpdateRequest(BaseModel):
    """Request payload for toggling provider availability safely."""

    model_config = ConfigDict(extra="forbid")

    is_available: bool


class ProviderDashboardSummary(BaseModel):
    """Live provider workload and booking counts (never fabricated)."""

    model_config = ConfigDict(extra="forbid")

    incoming_requests_count: int = Field(..., ge=0)
    active_jobs_count: int = Field(..., ge=0)
    completed_jobs_count: int = Field(..., ge=0)
    current_workload: int = Field(..., ge=0)
    max_active_workload: int = Field(..., ge=1)
    remaining_capacity: int = Field(..., ge=0)
    is_available: bool
    verification_status: VerificationStatus
    rating_average: float | None = Field(default=None, ge=1.0, le=5.0)
    rating_count: int = Field(..., ge=0)


class ProviderDashboardService:
    """Manages provider-side profile, availability, and real dashboard statistics."""

    def __init__(
        self,
        *,
        provider_profile_repository: ServiceProviderProfileRepository,
        service_category_repository: ServiceCategoryRepository,
        booking_repository: BookingRepository,
    ) -> None:
        self._profiles = provider_profile_repository
        self._categories = service_category_repository
        self._bookings = booking_repository

    async def get_profile(self, provider_user_id: str) -> ServiceProviderProfileResponse:
        """Fetch authenticated provider's profile."""
        try:
            profile = await self._profiles.find_by_user_id(provider_user_id)
        except RepositoryError as exc:
            logger.error("Failed loading provider profile (%s).", type(exc).__name__)
            raise ProviderDashboardDatabaseError("Failed to load provider profile.") from exc
        if profile is None:
            raise ProviderProfileNotFoundError("Service provider profile was not found.")
        return profile

    async def update_profile(
        self,
        provider_user_id: str,
        update: ServiceProviderProfileUpdateRequest,
    ) -> ServiceProviderProfileResponse:
        """Update permitted mutable provider profile fields (never verification/workload)."""
        current = await self.get_profile(provider_user_id)

        effective_primary = (
            update.primary_category_key
            if update.primary_category_key is not None
            else current.primary_category_key
        )
        effective_keys = (
            update.category_keys
            if update.category_keys is not None
            else current.category_keys
        )
        if effective_primary not in effective_keys:
            raise ProviderProfileValidationError(
                "primary_category_key must be included in category_keys."
            )

        if update.primary_category_key is not None or update.category_keys is not None:
            try:
                for key in set(effective_keys) | {effective_primary}:
                    cat = await self._categories.find_by_canonical_key(key, active_only=True)
                    if cat is None or cat.worker_type != "service_provider":
                        raise ProviderProfileValidationError(
                            f"Service category '{key}' is not active or valid for providers."
                        )
            except ProviderProfileValidationError:
                raise
            except RepositoryError as exc:
                logger.error("Category validation failed (%s).", type(exc).__name__)
                raise ProviderDashboardDatabaseError(
                    "Failed to validate service categories."
                ) from exc

        try:
            updated = await self._profiles.update_profile_by_user_id(provider_user_id, update)
        except RepositoryError as exc:
            logger.error("Provider profile update failed (%s).", type(exc).__name__)
            raise ProviderDashboardDatabaseError("Failed to update provider profile.") from exc
        if updated is None:
            raise ProviderProfileNotFoundError("Service provider profile was not found.")
        return updated

    async def set_availability(
        self,
        provider_user_id: str,
        *,
        is_available: bool,
    ) -> ServiceProviderProfileResponse:
        """Update provider availability flag safely."""
        try:
            updated = await self._profiles.set_availability_by_user_id(
                provider_user_id, is_available=is_available
            )
        except RepositoryError as exc:
            logger.error("Availability toggle failed (%s).", type(exc).__name__)
            raise ProviderDashboardDatabaseError("Failed to update availability.") from exc
        if updated is None:
            raise ProviderProfileNotFoundError("Service provider profile was not found.")
        return updated

    async def get_summary(self, provider_user_id: str) -> ProviderDashboardSummary:
        """Compute live provider metrics from persisted bookings and profile state."""
        profile = await self.get_profile(provider_user_id)
        try:
            bookings = await self._bookings.list_by_worker(provider_user_id, limit=200)
        except RepositoryError as exc:
            logger.error("Failed loading provider bookings summary (%s).", type(exc).__name__)
            raise ProviderDashboardDatabaseError(
                "Failed to load provider booking statistics."
            ) from exc

        incoming = sum(1 for bk in bookings if bk.status == "pending_acceptance")
        active = sum(1 for bk in bookings if bk.status in {"accepted", "in_progress"})
        completed = max(
            profile.completed_jobs_count,
            sum(1 for bk in bookings if bk.status == "completed"),
        )
        remaining = max(0, profile.max_active_workload - profile.current_workload)

        return ProviderDashboardSummary(
            incoming_requests_count=incoming,
            active_jobs_count=active,
            completed_jobs_count=completed,
            current_workload=profile.current_workload,
            max_active_workload=profile.max_active_workload,
            remaining_capacity=remaining,
            is_available=profile.is_available,
            verification_status=profile.verification_status,
            rating_average=profile.rating_average,
            rating_count=profile.rating_count,
        )
