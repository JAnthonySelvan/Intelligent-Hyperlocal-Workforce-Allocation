"""FastAPI HTTP endpoints for Service Provider Dashboard profile, availability, and metrics."""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from ...db.connection import get_database
from ...repositories.booking_repository import BookingRepository
from ...repositories.service_category_repository import ServiceCategoryRepository
from ...repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ...schemas.service_provider_profile import (
    ServiceProviderProfileResponse,
    ServiceProviderProfileUpdateRequest,
)
from ...schemas.user import UserResponse
from ...services.provider_dashboard_service import (
    ProviderAvailabilityUpdateRequest,
    ProviderDashboardDatabaseError,
    ProviderDashboardService,
    ProviderDashboardServiceError,
    ProviderDashboardSummary,
    ProviderProfileNotFoundError,
    ProviderProfileValidationError,
)
from ..dependencies.auth import require_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/providers", tags=["Service Providers"])


def get_provider_dashboard_service(
    database: Annotated[Any, Depends(get_database)],
) -> ProviderDashboardService:
    """Construct ``ProviderDashboardService`` using request-scoped repositories."""
    return ProviderDashboardService(
        provider_profile_repository=ServiceProviderProfileRepository(database),
        service_category_repository=ServiceCategoryRepository(database),
        booking_repository=BookingRepository(database),
    )


@router.get(
    "/me/summary",
    response_model=ProviderDashboardSummary,
    status_code=status.HTTP_200_OK,
    summary="Fetch live Service Provider workload and job statistics",
)
async def read_provider_summary(
    current_provider: Annotated[UserResponse, Depends(require_provider)],
    service: Annotated[ProviderDashboardService, Depends(get_provider_dashboard_service)],
) -> ProviderDashboardSummary:
    """Return actual booking counts and workload capacity for the authenticated provider."""
    try:
        return await service.get_summary(current_provider.id)
    except ProviderProfileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (ProviderDashboardDatabaseError, ProviderDashboardServiceError) as exc:
        logger.error("Provider summary failure (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to load provider dashboard summary.",
        ) from exc


@router.get(
    "/me/profile",
    response_model=ServiceProviderProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Read authenticated provider profile",
)
async def read_provider_profile(
    current_provider: Annotated[UserResponse, Depends(require_provider)],
    service: Annotated[ProviderDashboardService, Depends(get_provider_dashboard_service)],
) -> ServiceProviderProfileResponse:
    """Return the provider profile owned by the authenticated user."""
    try:
        return await service.get_profile(current_provider.id)
    except ProviderProfileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (ProviderDashboardDatabaseError, ProviderDashboardServiceError) as exc:
        logger.error("Provider profile read failure (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve provider profile.",
        ) from exc


@router.patch(
    "/me/profile",
    response_model=ServiceProviderProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Update mutable Service Provider profile fields",
)
async def update_provider_profile(
    payload: ServiceProviderProfileUpdateRequest,
    current_provider: Annotated[UserResponse, Depends(require_provider)],
    service: Annotated[ProviderDashboardService, Depends(get_provider_dashboard_service)],
) -> ServiceProviderProfileResponse:
    """Update client-mutable provider fields (never verification_status or workload)."""
    try:
        return await service.update_profile(current_provider.id, payload)
    except ProviderProfileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProviderProfileValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except (ProviderDashboardDatabaseError, ProviderDashboardServiceError) as exc:
        logger.error("Provider profile update failure (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update provider profile.",
        ) from exc


@router.patch(
    "/me/availability",
    response_model=ServiceProviderProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Toggle provider availability status",
)
async def update_provider_availability(
    payload: ProviderAvailabilityUpdateRequest,
    current_provider: Annotated[UserResponse, Depends(require_provider)],
    service: Annotated[ProviderDashboardService, Depends(get_provider_dashboard_service)],
) -> ServiceProviderProfileResponse:
    """Set ``is_available`` on the authenticated provider profile."""
    try:
        return await service.set_availability(
            current_provider.id, is_available=payload.is_available
        )
    except ProviderProfileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (ProviderDashboardDatabaseError, ProviderDashboardServiceError) as exc:
        logger.error("Provider availability update failure (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update provider availability.",
        ) from exc
