"""Pydantic schemas for Model 4 Service Price Prediction endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.ml.price_prediction.pricing_rules import (
    ALL_SERVICE_CATEGORIES,
    DAY_TYPES,
    DEMAND_LEVELS,
    LOCATION_ZONES,
    TASK_COMPLEXITIES,
    TIME_OF_DAY_LEVELS,
    URGENCY_LEVELS,
    WORKFLOW_CATEGORIES,
    WORKFLOW_TYPES,
)


class PricePredictionRequest(BaseModel):
    workflow_type: Literal["customer_to_provider", "customer_to_helper", "provider_to_helper"]
    service_category: str = Field(..., min_length=2, max_length=100)
    task_complexity: Literal["Low", "Medium", "High"]
    expected_duration_hours: float = Field(..., gt=0.0, le=72.0)
    distance_km: float = Field(..., ge=0.0, le=100.0)
    number_of_workers: int = Field(..., ge=1, le=50)
    urgency: Literal["Normal", "Urgent", "Emergency"]
    demand_level: Literal["Low", "Medium", "High"]
    worker_experience_years: float = Field(..., ge=0.0, le=50.0)
    time_of_day: Literal["Morning", "Afternoon", "Evening", "Night"]
    day_type: Literal["Weekday", "Weekend"]
    location_zone: Literal["Urban", "Semi-Urban", "Rural"]
    material_required: int = Field(..., ge=0, le=1)

    @model_validator(mode="after")
    def validate_category_and_workflow(self) -> "PricePredictionRequest":
        if self.service_category not in ALL_SERVICE_CATEGORIES:
            raise ValueError(f"Unsupported service_category: {self.service_category}")
        allowed = WORKFLOW_CATEGORIES.get(self.workflow_type, ())
        if self.service_category not in allowed:
            raise ValueError(
                f"service_category '{self.service_category}' is not valid for workflow_type '{self.workflow_type}'."
            )
        return self


class PricePredictionValue(BaseModel):
    estimated_price: float
    currency: str = "INR"


class PriceModelMetadata(BaseModel):
    model_version: str
    data_provenance: str = "synthetic_training_data"


class PricePredictionResponse(BaseModel):
    success: bool = True
    model: str = "XGBoost Regressor"
    prediction: PricePredictionValue
    model_metadata: PriceModelMetadata
    research_note: str = (
        "Preliminary price prediction model trained on controlled synthetic data. "
        "Real-world price validation is required."
    )


class PricePredictionHealthResponse(BaseModel):
    status: str
    model_loaded: bool
    model_version: str
    data_provenance: str = "synthetic_training_data"
