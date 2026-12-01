"""FastAPI route for Model 1 service request classification."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.schemas.classification_schema import ClassificationRequest, ClassificationResponse

router = APIRouter(prefix="/api/ml", tags=["Classification (Model 1)"])


@router.post("/classify", response_model=ClassificationResponse)
def classify_request(payload: ClassificationRequest, request: Request) -> ClassificationResponse:
    service = getattr(request.app.state, "classification_service", None)
    if service is None or service.model is None:
        raise HTTPException(status_code=503, detail="Classification model is not loaded.")
    try:
        result = service.predict(payload.request_text)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ClassificationResponse(success=True, **result)
