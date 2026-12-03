"""FastAPI HTTP route for advisory Model 4 service price prediction."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from ...schemas.user import UserResponse
from ...services.price_estimate_service import (
    PriceEstimateAdvisoryRequest,
    PriceEstimateAdvisoryResponse,
    PriceEstimateMLUnavailableError,
    PriceEstimateService,
    PriceEstimateServiceError,
    PriceEstimateValidationError,
)
from ..dependencies.auth import get_current_user

router = APIRouter(prefix="/price-estimate", tags=["Price Estimation (Model 4)"])


def get_price_estimate_service() -> PriceEstimateService:
    """Construct ``PriceEstimateService`` using cached backend settings."""
    return PriceEstimateService()


@router.post(
    "",
    response_model=PriceEstimateAdvisoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Request an advisory INR price estimate from ML Service Model 4",
)
async def estimate_service_price(
    payload: PriceEstimateAdvisoryRequest,
    _: Annotated[UserResponse, Depends(get_current_user)],
    service: Annotated[PriceEstimateService, Depends(get_price_estimate_service)],
) -> PriceEstimateAdvisoryResponse:
    """Call external Model 4 XGBoost service and return a clearly marked advisory estimate."""
    try:
        return await service.estimate_price(payload)
    except PriceEstimateValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except PriceEstimateMLUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except PriceEstimateServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed estimating service price.",
        ) from exc
