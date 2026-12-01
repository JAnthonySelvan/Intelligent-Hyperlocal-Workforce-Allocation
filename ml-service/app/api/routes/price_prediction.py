"""FastAPI routes for Model 4 Service Price Prediction."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.schemas.price_prediction import (
    PricePredictionHealthResponse,
    PricePredictionRequest,
    PricePredictionResponse,
)

router = APIRouter(prefix="/api/v1/ml/price-prediction", tags=["Price Prediction (Model 4)"])


@router.get("/health", response_model=PricePredictionHealthResponse)
def price_prediction_health(request: Request) -> PricePredictionHealthResponse:
    service = getattr(request.app.state, "price_prediction_service", None)
    loaded = bool(service and service.pipeline is not None)
    version = service.version if service else "unknown"
    return PricePredictionHealthResponse(
        status="ok" if loaded else "unavailable",
        model_loaded=loaded,
        model_version=version,
    )


@router.post("/predict", response_model=PricePredictionResponse)
def predict_service_price(
    payload: PricePredictionRequest,
    request: Request,
) -> PricePredictionResponse:
    service = getattr(request.app.state, "price_prediction_service", None)
    if service is None or service.pipeline is None:
        raise HTTPException(status_code=503, detail="Price prediction model is not loaded.")
    try:
        result = service.predict(payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Price prediction failed due to internal error.") from exc
    return PricePredictionResponse(success=True, **result)
