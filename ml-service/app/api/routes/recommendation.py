"""FastAPI route for Model 2 Hybrid Recommendation System."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.schemas.recommendation_schema import (
    RecommendationRequest,
    RecommendationResponse,
)

router = APIRouter(prefix="/api/ml", tags=["Recommendation (Model 2)"])


@router.post("/recommendations", response_model=RecommendationResponse)
def get_recommendations(
    payload: RecommendationRequest,
    request: Request,
) -> RecommendationResponse:
    service = getattr(request.app.state, "recommendation_service", None)
    if service is None or service.recommender is None:
        raise HTTPException(status_code=503, detail="Recommendation model is not loaded.")
    try:
        result = service.recommend(
            user_id=payload.user_id,
            top_k=payload.top_k,
            preferred_genres=payload.preferred_genres,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return RecommendationResponse(success=True, **result)
