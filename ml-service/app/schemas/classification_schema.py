"""Pydantic schemas for Model 1 classification endpoint."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ClassificationRequest(BaseModel):
    request_text: str = Field(..., min_length=2, max_length=2000)


class ClassificationResponse(BaseModel):
    success: bool = True
    predicted_category: str
    confidence: float
    probabilities: dict[str, float]
    model_version: str
