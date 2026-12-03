"""Admin-only HTTP routes for real MongoDB analytics, worker verification, and moderation."""

from __future__ import annotations

import logging
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ...db.connection import get_database
from ...repositories.booking_repository import BookingRepository
from ...repositories.helper_application_repository import HelperApplicationRepository
from ...repositories.helper_profile_repository import HelperProfileRepository
from ...repositories.helper_requirement_repository import HelperRequirementRepository
from ...repositories.notification_repository import NotificationRepository
from ...repositories.review_repository import ReviewRepository
from ...repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ...repositories.service_request_repository import ServiceRequestRepository
from ...repositories.user_repository import UserRepository
from ...schemas.user import UserResponse, UserRole
from ...schemas.worker_common import VerificationStatus
from ...services.admin_service import (
    AdminConflictError,
    AdminNotFoundError,
    AdminOverviewResponse,
    AdminService,
    AdminServiceError,
    AdminUserStatusUpdateRequest,
    AdminValidationError,
    AdminVerificationUpdateRequest,
    AdminWorkerRecord,
)
from ..dependencies.auth import require_admin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["Admin"])


def get_admin_service(database: Annotated[Any, Depends(get_database)]) -> AdminService:
    """Construct ``AdminService`` with repository abstractions."""
    return AdminService(
        user_repository=UserRepository(database),
        provider_profile_repository=ServiceProviderProfileRepository(database),
        helper_profile_repository=HelperProfileRepository(database),
        service_request_repository=ServiceRequestRepository(database),
        booking_repository=BookingRepository(database),
        review_repository=ReviewRepository(database),
        helper_requirement_repository=HelperRequirementRepository(database),
        helper_application_repository=HelperApplicationRepository(database),
        notification_repository=NotificationRepository(database),
    )


def _map_admin_error(exc: AdminServiceError) -> HTTPException:
    if isinstance(exc, AdminValidationError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))
    if isinstance(exc, AdminNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, AdminConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    logger.error("Admin route internal error (%s).", type(exc).__name__)
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Admin operation failed due to an internal error.",
    )


@router.get(
    "/overview",
    response_model=AdminOverviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Fetch real MongoDB platform counts for the Admin Console",
)
async def get_admin_overview(
    _: Annotated[UserResponse, Depends(require_admin)],
    service: Annotated[AdminService, Depends(get_admin_service)],
) -> AdminOverviewResponse:
    """Return real database counts without fabricated metrics."""
    try:
        return await service.get_overview()
    except AdminServiceError as exc:
        raise _map_admin_error(exc) from exc


@router.get(
    "/workers",
    response_model=list[AdminWorkerRecord],
    status_code=status.HTTP_200_OK,
    summary="List service providers and helpers for admin verification",
)
async def list_admin_workers(
    _: Annotated[UserResponse, Depends(require_admin)],
    service: Annotated[AdminService, Depends(get_admin_service)],
    worker_role: Literal["provider", "helper"] | None = Query(default=None),
    verification_status: VerificationStatus | None = Query(default=None),
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[AdminWorkerRecord]:
    """List workers with safe profile and user moderation fields."""
    try:
        return await service.list_workers(
            worker_role=worker_role,
            verification_status=verification_status,
            limit=limit,
        )
    except AdminServiceError as exc:
        raise _map_admin_error(exc) from exc


@router.patch(
    "/providers/{profile_id}/verify",
    response_model=AdminWorkerRecord,
    status_code=status.HTTP_200_OK,
    summary="Approve or reject a service provider profile verification",
)
async def verify_provider_profile(
    profile_id: str,
    payload: AdminVerificationUpdateRequest,
    _: Annotated[UserResponse, Depends(require_admin)],
    service: Annotated[AdminService, Depends(get_admin_service)],
) -> AdminWorkerRecord:
    """Update verification status on a service provider profile."""
    try:
        return await service.verify_worker_profile(
            worker_role="provider", profile_id=profile_id, update=payload
        )
    except AdminServiceError as exc:
        raise _map_admin_error(exc) from exc


@router.patch(
    "/helpers/{profile_id}/verify",
    response_model=AdminWorkerRecord,
    status_code=status.HTTP_200_OK,
    summary="Approve or reject a helper profile verification",
)
async def verify_helper_profile(
    profile_id: str,
    payload: AdminVerificationUpdateRequest,
    _: Annotated[UserResponse, Depends(require_admin)],
    service: Annotated[AdminService, Depends(get_admin_service)],
) -> AdminWorkerRecord:
    """Update verification status on a helper profile."""
    try:
        return await service.verify_worker_profile(
            worker_role="helper", profile_id=profile_id, update=payload
        )
    except AdminServiceError as exc:
        raise _map_admin_error(exc) from exc


@router.get(
    "/users",
    response_model=list[UserResponse],
    status_code=status.HTTP_200_OK,
    summary="List platform users for admin moderation",
)
async def list_admin_users(
    _: Annotated[UserResponse, Depends(require_admin)],
    service: Annotated[AdminService, Depends(get_admin_service)],
    role: UserRole | None = Query(default=None),
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[UserResponse]:
    """List non-deleted user records excluding password fields."""
    try:
        return await service.list_users(role=role, limit=limit)
    except AdminServiceError as exc:
        raise _map_admin_error(exc) from exc


@router.patch(
    "/users/{user_id}/status",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Activate or suspend a non-admin user account",
)
async def update_admin_user_status(
    user_id: str,
    payload: AdminUserStatusUpdateRequest,
    current_admin: Annotated[UserResponse, Depends(require_admin)],
    service: Annotated[AdminService, Depends(get_admin_service)],
) -> UserResponse:
    """Suspend or re-activate non-admin accounts."""
    try:
        return await service.update_user_status(
            admin_user=current_admin, user_id=user_id, payload=payload
        )
    except AdminServiceError as exc:
        raise _map_admin_error(exc) from exc
