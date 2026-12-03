"""FastAPI HTTP endpoints for Customer Dashboard metrics, request history, and profile edits."""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ...db.connection import get_database
from ...repositories.booking_repository import BookingRepository
from ...repositories.service_request_repository import ServiceRequestRepository
from ...repositories.user_repository import UserRepository
from ...schemas.service_request import ServiceRequestResponse
from ...schemas.user import UserResponse, UserUpdateRequest
from ...services.customer_dashboard_service import (
    CustomerDashboardDatabaseError,
    CustomerDashboardService,
    CustomerDashboardServiceError,
    CustomerDashboardSummary,
    CustomerNotFoundError,
)
from ..dependencies.auth import require_customer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/customers", tags=["Customers"])


def get_customer_dashboard_service(
    database: Annotated[Any, Depends(get_database)],
) -> CustomerDashboardService:
    """Construct ``CustomerDashboardService`` using request-scoped repositories."""
    return CustomerDashboardService(
        user_repository=UserRepository(database),
        service_request_repository=ServiceRequestRepository(database),
        booking_repository=BookingRepository(database),
    )


@router.get(
    "/me/summary",
    response_model=CustomerDashboardSummary,
    status_code=status.HTTP_200_OK,
    summary="Fetch live Customer Dashboard counts",
)
async def read_customer_summary(
    current_customer: Annotated[UserResponse, Depends(require_customer)],
    service: Annotated[CustomerDashboardService, Depends(get_customer_dashboard_service)],
) -> CustomerDashboardSummary:
    """Return real customer request & booking summary statistics from MongoDB."""
    try:
        return await service.get_summary(current_customer.id)
    except (CustomerDashboardDatabaseError, CustomerDashboardServiceError) as exc:
        logger.error("Customer summary failure (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to load customer dashboard summary.",
        ) from exc


@router.get(
    "/me/requests",
    response_model=list[ServiceRequestResponse],
    status_code=status.HTTP_200_OK,
    summary="List authenticated customer's service requests",
)
async def list_customer_requests(
    current_customer: Annotated[UserResponse, Depends(require_customer)],
    service: Annotated[CustomerDashboardService, Depends(get_customer_dashboard_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[ServiceRequestResponse]:
    """Return requests owned by the currently authenticated customer."""
    try:
        return await service.list_requests(current_customer.id, limit=limit)
    except (CustomerDashboardDatabaseError, CustomerDashboardServiceError) as exc:
        logger.error("Customer requests list failure (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve customer service requests.",
        ) from exc


@router.patch(
    "/me/profile",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Update authenticated customer's profile details",
)
async def update_customer_profile(
    payload: UserUpdateRequest,
    current_customer: Annotated[UserResponse, Depends(require_customer)],
    service: Annotated[CustomerDashboardService, Depends(get_customer_dashboard_service)],
) -> UserResponse:
    """Update full_name, phone, or default_location for the authenticated customer."""
    try:
        return await service.update_profile(current_customer.id, payload)
    except CustomerNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (CustomerDashboardDatabaseError, CustomerDashboardServiceError) as exc:
        logger.error("Customer profile update failure (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update customer profile.",
        ) from exc
