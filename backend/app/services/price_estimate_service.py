"""Advisory Model 4 price estimation service communicating with the ML FastAPI service."""

from __future__ import annotations

import logging
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..core.config import Settings, get_cached_settings
from ..schemas.worker_common import (
    HELPER_SKILL_KEY_TO_LABEL,
    SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL,
    ensure_finite_float,
    normalize_required_text,
    reject_bool_numeric,
)

logger = logging.getLogger(__name__)

_WORKFLOW_VALID_LABELS: dict[str, tuple[str, ...]] = {
    "customer_to_provider": (
        "Electrician",
        "Plumber",
        "Carpenter",
        "Painter",
        "AC Technician",
        "Cleaning Service",
    ),
    "customer_to_helper": (
        "Furniture Moving",
        "Loading and Unloading",
        "Packing Assistance",
        "Gardening",
        "Event Setup",
        "General Labour",
        "Cleaning Assistance",
    ),
    "provider_to_helper": (
        "Construction Assistance",
        "Painting Assistance",
        "Loading and Unloading",
        "General Labour",
        "Event Setup",
        "Cleaning Assistance",
    ),
}

_URGENCY_NORMALIZATION: dict[str, Literal["Normal", "Urgent", "Emergency"]] = {
    "normal": "Normal",
    "low": "Normal",
    "medium": "Normal",
    "high": "Urgent",
    "urgent": "Urgent",
    "emergency": "Emergency",
}


class PriceEstimateServiceError(Exception):
    """Base error raised by ``PriceEstimateService``."""


class PriceEstimateValidationError(PriceEstimateServiceError):
    """Raised when category/workflow combination cannot map cleanly to Model 4 taxonomy."""


class PriceEstimateMLUnavailableError(PriceEstimateServiceError):
    """Raised when the external ML FastAPI service is unavailable or times out."""


class PriceEstimateAdvisoryRequest(BaseModel):
    """Validated frontend payload for advisory Model 4 price estimation."""

    model_config = ConfigDict(extra="forbid")

    workflow_type: Literal["customer_to_provider", "customer_to_helper", "provider_to_helper"] = (
        "customer_to_provider"
    )
    service_category: str = Field(..., min_length=2, max_length=100)
    task_complexity: Literal["Low", "Medium", "High"] = "Medium"
    expected_duration_hours: float = Field(default=2.0, gt=0.0, le=72.0)
    distance_km: float = Field(default=5.0, ge=0.0, le=100.0)
    number_of_workers: int = Field(default=1, ge=1, le=50)
    urgency: str = Field(default="Normal", min_length=2, max_length=32)
    demand_level: Literal["Low", "Medium", "High"] = "Medium"
    worker_experience_years: float = Field(default=3.0, ge=0.0, le=50.0)
    time_of_day: Literal["Morning", "Afternoon", "Evening", "Night"] = "Morning"
    day_type: Literal["Weekday", "Weekend"] = "Weekday"
    location_zone: Literal["Urban", "Semi-Urban", "Rural"] = "Urban"
    material_required: bool = False

    @field_validator(
        "expected_duration_hours",
        "distance_km",
        "number_of_workers",
        "worker_experience_years",
        mode="before",
    )
    @classmethod
    def reject_bools(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("expected_duration_hours", "distance_km", "worker_experience_years")
    @classmethod
    def finite_floats(cls, value: float) -> float:
        checked = ensure_finite_float(value)
        assert checked is not None
        return checked

    @field_validator("service_category", mode="before")
    @classmethod
    def validate_category_text(cls, value: object) -> str:
        return normalize_required_text(
            value, field_name="service_category", min_length=2, max_length=100
        )


class PriceEstimateAdvisoryResponse(BaseModel):
    """Advisory price response surfaced with explicit synthetic model disclaimer."""

    model_config = ConfigDict(extra="forbid")

    advisory_only: Literal[True] = True
    estimated_price: float
    currency: str = "INR"
    workflow_type: str
    service_category_label: str
    model: str
    model_version: str
    data_provenance: str
    research_note: str


def resolve_model4_category_label(workflow_type: str, raw_category: str) -> str:
    """Resolve canonical keys or display labels strictly into Model 4 supported taxonomy."""
    stripped = raw_category.strip()
    lowered = stripped.lower()

    if lowered in SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL:
        label = SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL[lowered]
    elif lowered in HELPER_SKILL_KEY_TO_LABEL:
        label = HELPER_SKILL_KEY_TO_LABEL[lowered]
    elif lowered == "cleaning":
        label = "Cleaning Service"
    else:
        label = stripped

    allowed = _WORKFLOW_VALID_LABELS.get(workflow_type, ())
    if label not in allowed:
        raise PriceEstimateValidationError(
            f"Service category '{raw_category}' (resolved '{label}') is not supported by Model 4 for workflow '{workflow_type}'."
        )
    return label


def normalize_model4_urgency(raw_urgency: str) -> Literal["Normal", "Urgent", "Emergency"]:
    normalized = _URGENCY_NORMALIZATION.get(raw_urgency.strip().lower())
    if normalized is None:
        raise PriceEstimateValidationError(
            f"Unsupported urgency value '{raw_urgency}'. Expected normal, urgent, or emergency."
        )
    return normalized


class PriceEstimateService:
    """Calls external ML FastAPI Model 4 prediction endpoint over HTTP."""

    def __init__(self, *, settings: Settings | None = None) -> None:
        self._settings = settings or get_cached_settings()

    async def estimate_price(
        self, payload: PriceEstimateAdvisoryRequest
    ) -> PriceEstimateAdvisoryResponse:
        """Forward validated inputs to ``POST /api/v1/ml/price-prediction/predict``."""
        category_label = resolve_model4_category_label(
            payload.workflow_type, payload.service_category
        )
        urgency_label = normalize_model4_urgency(payload.urgency)

        ml_payload = {
            "workflow_type": payload.workflow_type,
            "service_category": category_label,
            "task_complexity": payload.task_complexity,
            "expected_duration_hours": float(payload.expected_duration_hours),
            "distance_km": float(payload.distance_km),
            "number_of_workers": int(payload.number_of_workers),
            "urgency": urgency_label,
            "demand_level": payload.demand_level,
            "worker_experience_years": float(payload.worker_experience_years),
            "time_of_day": payload.time_of_day,
            "day_type": payload.day_type,
            "location_zone": payload.location_zone,
            "material_required": 1 if payload.material_required else 0,
        }

        target_url = f"{self._settings.ml_service_base_url}/api/v1/ml/price-prediction/predict"
        timeout = float(getattr(self._settings, "ml_service_timeout_seconds", 5.0))
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(target_url, json=ml_payload)
        except httpx.HTTPError as exc:
            logger.warning("Model 4 ML service HTTP failure (%s).", type(exc).__name__)
            raise PriceEstimateMLUnavailableError(
                "Advisory ML pricing service is currently unavailable. Please proceed without price prediction or retry later."
            ) from exc

        if response.status_code != 200:
            logger.warning("Model 4 ML service returned status=%s.", response.status_code)
            raise PriceEstimateMLUnavailableError(
                f"Advisory ML pricing service returned HTTP {response.status_code}."
            )

        data = response.json()
        prediction = data.get("prediction") or {}
        meta = data.get("model_metadata") or {}
        return PriceEstimateAdvisoryResponse(
            advisory_only=True,
            estimated_price=round(float(prediction["estimated_price"]), 2),
            currency=str(prediction.get("currency") or "INR"),
            workflow_type=payload.workflow_type,
            service_category_label=category_label,
            model=str(data.get("model") or "XGBoost Regressor"),
            model_version=str(meta.get("model_version") or "unknown"),
            data_provenance=str(meta.get("data_provenance") or "synthetic_training_data"),
            research_note=str(
                data.get("research_note")
                or "Preliminary price prediction model trained on controlled synthetic data. Real-world price validation is required."
            ),
        )
