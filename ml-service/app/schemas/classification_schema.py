"""Pydantic schemas for Model 1 classification endpoint."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class ClassificationRequest(BaseModel):
    request_text: str = Field(..., min_length=2, max_length=2000)

    @field_validator("request_text", mode="before")
    @classmethod
    def strip_request_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class ClassificationResponse(BaseModel):
    success: bool = True
    predicted_category: str
    confidence: float
    probabilities: dict[str, float]
    status: Literal["classified", "ambiguous", "potential_multi_service", "out_of_scope"] = "classified"
    needs_clarification: bool = False
    secondary_categories: list[str] = Field(default_factory=list)
    clarification_reason: Optional[str] = None
    model_version: str
