"""FastAPI routes for Helper Dashboards, C2H/P2H Requirements, Applications, and Model 3 Scoring."""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ...db.connection import get_database
from ...repositories.booking_repository import BookingRepository
from ...repositories.helper_application_repository import HelperApplicationRepository
from ...repositories.helper_profile_repository import HelperProfileRepository
from ...repositories.helper_requirement_repository import (
    HelperRequirementRepository,
    NearbyHelperRequirementItem,
)
from ...repositories.notification_repository import NotificationRepository
from ...repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ...repositories.user_repository import UserRepository
from ...schemas.helper_application import (
    HelperApplicationResponse,
    HelperApplicationStatusUpdateRequest,
)
from ...schemas.helper_profile import HelperProfileResponse, HelperProfileUpdateRequest
from ...schemas.helper_requirement import (
    HelperRequirementCreateRequest,
    HelperRequirementResponse,
    HelperRequirementStatus,
)
from ...schemas.user import UserResponse
from ...services.helper_workflow_service import (
    HelperApplicationViewItem,
    HelperApplyPayload,
    HelperAvailabilityRequest,
    HelperDashboardSummary,
    HelperInvitePayload,
    HelperWorkflowAuthorizationError,
    HelperWorkflowConflictError,
    HelperWorkflowNotFoundError,
    HelperWorkflowService,
    HelperWorkflowServiceError,
    HelperWorkflowValidationError,
    Model3HelperEvaluationResult,
)
from ..dependencies.auth import get_current_user, require_helper, require_roles

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Helper Workflows"])


def get_helper_workflow_service(
    database: Annotated[Any, Depends(get_database)],
) -> HelperWorkflowService:
    """Construct ``HelperWorkflowService`` with request-scoped repositories."""
    return HelperWorkflowService(
        helper_requirement_repository=HelperRequirementRepository(database),
        helper_application_repository=HelperApplicationRepository(database),
        helper_profile_repository=HelperProfileRepository(database),
        provider_profile_repository=ServiceProviderProfileRepository(database),
        booking_repository=BookingRepository(database),
        user_repository=UserRepository(database),
        notification_repository=NotificationRepository(database),
    )


def _map_helper_error(exc: HelperWorkflowServiceError) -> HTTPException:
    if isinstance(exc, HelperWorkflowValidationError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))
    if isinstance(exc, HelperWorkflowNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, HelperWorkflowAuthorizationError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, HelperWorkflowConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    logger.error("Helper workflow internal error (%s).", type(exc).__name__)
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Helper workflow operation failed due to an internal error.",
    )


@router.get(
    "/helpers/me/summary",
    response_model=HelperDashboardSummary,
    status_code=status.HTTP_200_OK,
    summary="Fetch real dashboard summary metrics for authenticated helper",
)
async def get_helper_summary(
    current_helper: Annotated[UserResponse, Depends(require_helper)],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
) -> HelperDashboardSummary:
    try:
        return await service.get_helper_dashboard_summary(current_helper)
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.get(
    "/helpers/me/profile",
    response_model=HelperProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Fetch authenticated helper profile",
)
async def get_helper_profile(
    current_helper: Annotated[UserResponse, Depends(require_helper)],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
) -> HelperProfileResponse:
    try:
        return await service.get_helper_profile(current_helper)
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.patch(
    "/helpers/me/profile",
    response_model=HelperProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Update authenticated helper profile skills and preferences",
)
async def update_helper_profile(
    payload: HelperProfileUpdateRequest,
    current_helper: Annotated[UserResponse, Depends(require_helper)],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
) -> HelperProfileResponse:
    try:
        return await service.update_helper_profile(current_helper, payload)
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.patch(
    "/helpers/me/availability",
    response_model=HelperProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Toggle authenticated helper availability",
)
async def toggle_helper_availability(
    payload: HelperAvailabilityRequest,
    current_helper: Annotated[UserResponse, Depends(require_helper)],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
) -> HelperProfileResponse:
    try:
        return await service.toggle_helper_availability(
            current_helper, is_available=payload.is_available
        )
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.post(
    "/helper-requirements",
    response_model=HelperRequirementResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a customer_to_helper or provider_to_helper requirement",
)
async def create_helper_requirement(
    payload: HelperRequirementCreateRequest,
    actor: Annotated[UserResponse, Depends(require_roles("customer", "provider"))],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
) -> HelperRequirementResponse:
    try:
        return await service.create_requirement(actor, payload)
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.get(
    "/helper-requirements/mine",
    response_model=list[HelperRequirementResponse],
    status_code=status.HTTP_200_OK,
    summary="List helper requirements posted by the authenticated customer or provider",
)
async def list_my_helper_requirements(
    actor: Annotated[UserResponse, Depends(require_roles("customer", "provider"))],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
    status_filter: HelperRequirementStatus | None = Query(default=None, alias="status"),
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[HelperRequirementResponse]:
    try:
        return await service.list_my_requirements(
            actor, status_filter=status_filter, limit=limit
        )
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.get(
    "/helper-requirements/nearby",
    response_model=list[NearbyHelperRequirementItem],
    status_code=status.HTTP_200_OK,
    summary="Discover nearby open C2H and P2H requirements matching helper skills",
)
async def list_nearby_open_requirements(
    current_helper: Annotated[UserResponse, Depends(require_helper)],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
    max_distance_km: Annotated[float, Query(ge=1.0, le=100.0)] = 25.0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[NearbyHelperRequirementItem]:
    try:
        return await service.find_nearby_open_requirements(
            current_helper, max_distance_km=max_distance_km, limit=limit
        )
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.post(
    "/helper-requirements/{requirement_id}/evaluate-helpers",
    response_model=Model3HelperEvaluationResult,
    status_code=status.HTTP_200_OK,
    summary="Evaluate nearby eligible helpers using ML Model 3 Suitability scoring",
)
async def evaluate_helpers_for_requirement(
    requirement_id: str,
    actor: Annotated[UserResponse, Depends(require_roles("customer", "provider"))],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
    max_distance_km: Annotated[float, Query(ge=1.0, le=100.0)] = 25.0,
) -> Model3HelperEvaluationResult:
    try:
        return await service.evaluate_helpers_with_model3(
            actor, requirement_id=requirement_id, max_distance_km=max_distance_km
        )
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.post(
    "/helper-requirements/{requirement_id}/apply",
    response_model=HelperApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Apply to an open helper requirement",
)
async def apply_to_helper_requirement(
    requirement_id: str,
    payload: HelperApplyPayload,
    current_helper: Annotated[UserResponse, Depends(require_helper)],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
) -> HelperApplicationResponse:
    try:
        return await service.apply_to_requirement(
            current_helper, requirement_id=requirement_id, payload=payload
        )
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.post(
    "/helper-requirements/{requirement_id}/invite",
    response_model=HelperApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invite a nearby helper to an open requirement",
)
async def invite_helper_to_requirement(
    requirement_id: str,
    payload: HelperInvitePayload,
    actor: Annotated[UserResponse, Depends(require_roles("customer", "provider"))],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
) -> HelperApplicationResponse:
    try:
        return await service.invite_helper(
            actor, requirement_id=requirement_id, payload=payload
        )
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.get(
    "/helper-requirements/{requirement_id}/applications",
    response_model=list[HelperApplicationViewItem],
    status_code=status.HTTP_200_OK,
    summary="List helper applications and invitations for a requester-owned requirement",
)
async def list_requirement_applications(
    requirement_id: str,
    actor: Annotated[UserResponse, Depends(require_roles("customer", "provider"))],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
) -> list[HelperApplicationViewItem]:
    try:
        return await service.list_applications_for_requirement(
            actor, requirement_id=requirement_id
        )
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.get(
    "/helper-applications/mine",
    response_model=list[HelperApplicationViewItem],
    status_code=status.HTTP_200_OK,
    summary="List authenticated helper's applications and invitations",
)
async def list_my_helper_applications(
    current_helper: Annotated[UserResponse, Depends(require_helper)],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
) -> list[HelperApplicationViewItem]:
    try:
        return await service.list_my_applications(current_helper)
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc


@router.patch(
    "/helper-applications/{application_id}",
    response_model=HelperApplicationResponse,
    status_code=status.HTTP_200_OK,
    summary="Shortlist, accept, reject, withdraw, or cancel a helper application",
)
async def transition_helper_application(
    application_id: str,
    payload: HelperApplicationStatusUpdateRequest,
    actor: Annotated[UserResponse, Depends(get_current_user)],
    service: Annotated[HelperWorkflowService, Depends(get_helper_workflow_service)],
) -> HelperApplicationResponse:
    try:
        return await service.transition_application(
            actor, application_id=application_id, target_status=payload.status
        )
    except HelperWorkflowServiceError as exc:
        raise _map_helper_error(exc) from exc
