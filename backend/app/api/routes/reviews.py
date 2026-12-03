"""FastAPI HTTP endpoints for post-completion customer reviews."""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from ...db.connection import get_database
from ...repositories.booking_repository import BookingRepository
from ...repositories.helper_profile_repository import HelperProfileRepository
from ...repositories.review_repository import ReviewRepository
from ...repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ...schemas.review import ReviewCreateRequest, ReviewResponse
from ...schemas.user import UserResponse
from ...services.review_service import (
    ReviewAuthorizationError,
    ReviewConflictError,
    ReviewDatabaseError,
    ReviewNotFoundError,
    ReviewService,
    ReviewServiceError,
    ReviewValidationError,
)
from ..dependencies.auth import require_roles

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reviews", tags=["Reviews"])


def get_review_service(
    database: Annotated[Any, Depends(get_database)],
) -> ReviewService:
    return ReviewService(
        review_repository=ReviewRepository(database),
        booking_repository=BookingRepository(database),
        provider_profile_repository=ServiceProviderProfileRepository(database),
        helper_profile_repository=HelperProfileRepository(database),
    )


@router.post(
    "",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a verified review for a completed customer or provider booking",
)
async def submit_booking_review(
    payload: ReviewCreateRequest,
    current_requester: Annotated[UserResponse, Depends(require_roles("customer", "provider"))],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ReviewResponse:
    """Create a 1..5 review and update aggregate worker ratings atomically."""
    try:
        return await service.submit_review(
            customer_id=current_requester.id,
            payload=payload,
        )
    except ReviewValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except ReviewNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ReviewAuthorizationError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ReviewConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except (ReviewDatabaseError, ReviewServiceError) as exc:
        logger.error("Review submission error (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit booking review.",
        ) from exc


@router.get(
    "/me",
    response_model=list[ReviewResponse],
    status_code=status.HTTP_200_OK,
    summary="List reviews submitted by the authenticated customer",
)
async def list_my_reviews(
    current_requester: Annotated[UserResponse, Depends(require_roles("customer", "provider"))],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> list[ReviewResponse]:
    try:
        return await service.list_customer_reviews(current_requester.id)
    except (ReviewDatabaseError, ReviewServiceError) as exc:
        logger.error("List reviews error (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to load reviews.",
        ) from exc
