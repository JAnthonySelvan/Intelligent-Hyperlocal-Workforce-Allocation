"""Service layer for Customer Dashboard metrics, request history, and profile edits."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field

from ..repositories.base import RepositoryError
from ..repositories.booking_repository import BookingRepository
from ..repositories.service_request_repository import ServiceRequestRepository
from ..repositories.user_repository import UserRepository
from ..schemas.service_request import ServiceRequestResponse
from ..schemas.user import UserResponse, UserUpdateRequest

logger = logging.getLogger(__name__)


class CustomerDashboardServiceError(RuntimeError):
    """Base error raised in CustomerDashboardService."""


class CustomerDashboardDatabaseError(CustomerDashboardServiceError):
    """Raised when querying or updating customer records fails in MongoDB."""


class CustomerNotFoundError(CustomerDashboardServiceError):
    """Raised when the authenticated customer account cannot be located."""


class CustomerDashboardSummary(BaseModel):
    """Real database-backed counts displayed on ``/customer/dashboard``."""

    model_config = ConfigDict(extra="forbid")

    total_requests: int = Field(..., ge=0)
    pending_requests: int = Field(..., ge=0)
    active_bookings: int = Field(..., ge=0)
    completed_services: int = Field(..., ge=0)


class CustomerDashboardService:
    """Computes customer dashboard summaries and exposes customer-owned history."""

    def __init__(
        self,
        *,
        user_repository: UserRepository,
        service_request_repository: ServiceRequestRepository,
        booking_repository: BookingRepository,
    ) -> None:
        self._users = user_repository
        self._requests = service_request_repository
        self._bookings = booking_repository

    async def get_summary(self, customer_id: str) -> CustomerDashboardSummary:
        """Aggregate live counts from ``service_requests`` and ``bookings``."""
        try:
            requests = await self._requests.list_by_requester(customer_id, limit=200)
            bookings = await self._bookings.list_by_requester(customer_id, limit=200)
        except RepositoryError as exc:
            logger.error("Failed to compute customer summary (%s).", type(exc).__name__)
            raise CustomerDashboardDatabaseError(
                "Failed to load customer dashboard statistics."
            ) from exc

        pending_requests = sum(
            1
            for req in requests
            if req.status in {"open", "provider_selected", "draft", "needs_clarification"}
        )
        active_bookings = sum(
            1
            for bk in bookings
            if bk.status in {"pending_acceptance", "accepted", "in_progress"}
        )
        completed_services = sum(1 for bk in bookings if bk.status == "completed")

        return CustomerDashboardSummary(
            total_requests=len(requests),
            pending_requests=pending_requests,
            active_bookings=active_bookings,
            completed_services=completed_services,
        )

    async def list_requests(
        self,
        customer_id: str,
        *,
        limit: int = 50,
    ) -> list[ServiceRequestResponse]:
        """Return newest-first requests owned by ``customer_id``."""
        try:
            return await self._requests.list_by_requester(customer_id, limit=limit)
        except RepositoryError as exc:
            logger.error("Failed to list customer requests (%s).", type(exc).__name__)
            raise CustomerDashboardDatabaseError(
                "Failed to load customer service requests."
            ) from exc

    async def update_profile(
        self,
        customer_id: str,
        update: UserUpdateRequest,
    ) -> UserResponse:
        """Update allowed profile fields for the authenticated customer."""
        try:
            updated = await self._users.update_user(customer_id, update)
        except RepositoryError as exc:
            logger.error("Failed to update customer profile (%s).", type(exc).__name__)
            raise CustomerDashboardDatabaseError("Failed to update customer profile.") from exc
        if updated is None:
            raise CustomerNotFoundError("Authenticated customer account was not found.")
        return updated
