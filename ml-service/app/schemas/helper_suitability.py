"""Pydantic schemas for Model 3 Helper Suitability endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class HelperSuitabilityRequest(BaseModel):
    required_skill: str = Field(..., min_length=2, max_length=100)
    helper_skills: list[str] = Field(..., min_length=1)
    skill_match: float = Field(..., ge=0.0, le=1.0)
    distance_km: float = Field(..., ge=0.0, le=100.0)
    availability: int = Field(..., ge=0, le=1)
    experience_years: float = Field(..., ge=0.0, le=50.0)
    rating: float = Field(..., ge=1.0, le=5.0)
    completed_jobs: int = Field(..., ge=0)
    cancellation_rate: float = Field(..., ge=0.0, le=1.0)
    response_time_minutes: float = Field(..., ge=0.0, le=1440.0)
    reliability_score: float = Field(..., ge=0.0, le=1.0)
    current_workload: int = Field(..., ge=0, le=50)

    @field_validator("helper_skills")
    @classmethod
    def validate_helper_skills(cls, v: list[str]) -> list[str]:
        cleaned = [s.strip() for s in v if s.strip()]
        if not cleaned:
            raise ValueError("helper_skills must contain at least one non-empty skill.")
        return cleaned


class SuitabilityPrediction(BaseModel):
    suitability_label: Literal[0, 1]
    suitability: Literal["Suitable", "Unsuitable"]
    suitability_probability: float


class SuitabilityExplanation(BaseModel):
    important_factors: list[str]


class HelperSuitabilityResponse(BaseModel):
    success: bool = True
    model: str = "Random Forest"
    model_version: str
    prediction: SuitabilityPrediction
    explanation: SuitabilityExplanation
    data_provenance: str = "synthetic_training_data"
    research_note: str = "Preliminary model; real-world validation required."


class HelperSuitabilityHealthResponse(BaseModel):
    status: str
    model_loaded: bool
    model_version: str
    data_provenance: str = "synthetic_training_data"
