"""Pydantic schemas for Model 2 recommendation endpoint."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class RecommendationRequest(BaseModel):
    user_id: int = Field(..., ge=1, description="Target user ID (positive integer)")
    top_k: int = Field(5, ge=1, le=50, description="Number of recommendations (1-50)")
    preferred_genres: Optional[list[str]] = Field(
        default=None,
        description="Optional explicit genre preferences for cold-start users",
    )


class RecommendationItem(BaseModel):
    item_id: int
    item_title: str
    content_score: float
    collaborative_score: float
    hybrid_score: float
    is_cold_start: bool
    reason: str


class RecommendationResponse(BaseModel):
    success: bool = True
    user_id: int
    top_k: int
    is_cold_start_user: bool
    model_version: str
    ignored_genres: list[str] = Field(default_factory=list)
    validation_message: Optional[str] = None
    recommendations: list[RecommendationItem]
