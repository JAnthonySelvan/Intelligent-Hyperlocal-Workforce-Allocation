"""FastAPI HTTP endpoints for Customer -> Provider booking creation and status transitions."""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status

from ...db.connection import get_database
from ...repositories.booking_repository import BookingRepository
from ...repositories.helper_profile_repository import HelperProfileRepository
from ...repositories.helper_requirement_repository import HelperRequirementRepository
from ...repositories.notification_repository import NotificationRepository
from ...repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ...repositories.service_request_repository import ServiceRequestRepository
from ...repositories.user_repository import UserRepository
from ...schemas.booking import BookingResponse, BookingStatus
from ...schemas.user import UserResponse
from ...services.booking_service import (
    BookingAction,
    BookingActionRequest,
    BookingAuthorizationError,
    BookingConflictError,
    BookingDatabaseError,
    BookingNotFoundError,
    BookingService,
    BookingServiceError,
    BookingValidationError,
    BookingViewItem,
    CustomerSelectProviderRequest,
)
from ..dependencies.auth import get_current_user, require_roles

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/bookings", tags=["Bookings"])


def get_booking_service(
    database: Annotated[Any, Depends(get_database)],
) -> BookingService:
    """Construct ``BookingService`` with request-scoped MongoDB repositories."""
    return BookingService(
        booking_repository=BookingRepository(database),
        service_request_repository=ServiceRequestRepository(database),
        user_repository=UserRepository(database),
        provider_profile_repository=ServiceProviderProfileRepository(database),
        notification_repository=NotificationRepository(database),
        helper_profile_repository=HelperProfileRepository(database),
        helper_requirement_repository=HelperRequirementRepository(database),
    )


def _map_booking_error(exc: Exception) -> HTTPException:
    if isinstance(exc, BookingValidationError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))
    if isinstance(exc, BookingNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, BookingAuthorizationError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, BookingConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    logger.error("Booking route internal error (%s).", type(exc).__name__)
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Booking operation failed due to an internal error.",
    )


@router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a customer_to_provider booking for an open service request",
)
async def create_provider_booking(
    payload: CustomerSelectProviderRequest,
    current_customer: Annotated[UserResponse, Depends(require_roles("customer"))],
    service: Annotated[BookingService, Depends(get_booking_service)],
) -> BookingResponse:
    """Re-validate eligibility, prevent duplicates, and create a ``pending_acceptance`` booking."""
    try:
        return await service.create_c2p_booking(
            customer_id=current_customer.id,
            payload=payload,
        )
    except BookingServiceError as exc:
        raise _map_booking_error(exc) from exc


@router.get(
    "",
    response_model=list[BookingViewItem],
    status_code=status.HTTP_200_OK,
    summary="List authenticated customer's or worker's bookings",
)
async def list_my_bookings(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    service: Annotated[BookingService, Depends(get_booking_service)],
    status_filter: BookingStatus | None = Query(default=None, alias="status"),
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[BookingViewItem]:
    """Return privacy-safe bookings owned by the authenticated user."""
    try:
        return await service.list_bookings_for_user(
            user=current_user,
            status_filter=status_filter,
            limit=limit,
        )
    except BookingServiceError as exc:
        raise _map_booking_error(exc) from exc


async def _execute_transition(
    booking_id: str,
    action: BookingAction,
    actor: UserResponse,
    payload: BookingActionRequest | None,
    service: BookingService,
) -> BookingResponse:
    try:
        return await service.transition_booking(
            booking_id=booking_id,
            actor=actor,
            action=action,
            reason=payload.reason if payload is not None else None,
        )
    except (BookingServiceError, BookingDatabaseError) as exc:
        raise _map_booking_error(exc) from exc


@router.post(
    "/{booking_id}/accept",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    summary="Accept an incoming pending booking as the assigned worker",
)
async def accept_booking(
    booking_id: str,
    current_worker: Annotated[UserResponse, Depends(require_roles("provider", "helper"))],
    service: Annotated[BookingService, Depends(get_booking_service)],
    payload: Annotated[BookingActionRequest | None, Body()] = None,
) -> BookingResponse:
    return await _execute_transition(booking_id, "accept", current_worker, payload, service)


@router.post(
    "/{booking_id}/reject",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    summary="Reject a pending booking as the assigned worker",
)
async def reject_booking(
    booking_id: str,
    current_worker: Annotated[UserResponse, Depends(require_roles("provider", "helper"))],
    service: Annotated[BookingService, Depends(get_booking_service)],
    payload: Annotated[BookingActionRequest | None, Body()] = None,
) -> BookingResponse:
    return await _execute_transition(booking_id, "reject", current_worker, payload, service)


@router.post(
    "/{booking_id}/start",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    summary="Start work on an accepted booking",
)
async def start_booking(
    booking_id: str,
    current_worker: Annotated[UserResponse, Depends(require_roles("provider", "helper"))],
    service: Annotated[BookingService, Depends(get_booking_service)],
    payload: Annotated[BookingActionRequest | None, Body()] = None,
) -> BookingResponse:
    return await _execute_transition(booking_id, "start", current_worker, payload, service)


@router.post(
    "/{booking_id}/complete",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    summary="Mark an in-progress booking completed and release workload",
)
async def complete_booking(
    booking_id: str,
    current_worker: Annotated[UserResponse, Depends(require_roles("provider", "helper"))],
    service: Annotated[BookingService, Depends(get_booking_service)],
    payload: Annotated[BookingActionRequest | None, Body()] = None,
) -> BookingResponse:
    return await _execute_transition(booking_id, "complete", current_worker, payload, service)


@router.post(
    "/{booking_id}/cancel",
    response_model=BookingResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel a customer or provider-requester booking before work starts",
)
async def cancel_booking(
    booking_id: str,
    current_requester: Annotated[UserResponse, Depends(require_roles("customer", "provider"))],
    service: Annotated[BookingService, Depends(get_booking_service)],
    payload: Annotated[BookingActionRequest | None, Body()] = None,
) -> BookingResponse:
    return await _execute_transition(booking_id, "cancel", current_requester, payload, service)
