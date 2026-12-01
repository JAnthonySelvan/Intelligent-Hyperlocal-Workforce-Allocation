"""FastAPI routes for Model 3 Helper Suitability Prediction."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.schemas.helper_suitability import (
    HelperSuitabilityHealthResponse,
    HelperSuitabilityRequest,
    HelperSuitabilityResponse,
)

router = APIRouter(prefix="/api/v1/ml/helper-suitability", tags=["Helper Suitability (Model 3)"])


@router.get("/health", response_model=HelperSuitabilityHealthResponse)
def helper_suitability_health(request: Request) -> HelperSuitabilityHealthResponse:
    service = getattr(request.app.state, "helper_suitability_service", None)
    loaded = bool(service and service.pipeline is not None)
    version = service.version if service else "unknown"
    return HelperSuitabilityHealthResponse(
        status="ok" if loaded else "unavailable",
        model_loaded=loaded,
        model_version=version,
    )


@router.post("/predict", response_model=HelperSuitabilityResponse)
def predict_helper_suitability(
    payload: HelperSuitabilityRequest,
    request: Request,
) -> HelperSuitabilityResponse:
    service = getattr(request.app.state, "helper_suitability_service", None)
    if service is None or service.pipeline is None:
        raise HTTPException(status_code=503, detail="Helper suitability model is not loaded.")
    try:
        result = service.predict(payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Prediction failed due to internal error.") from exc
    return HelperSuitabilityResponse(success=True, **result)
