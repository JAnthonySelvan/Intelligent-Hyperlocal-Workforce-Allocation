"""Shared canonical taxonomy, geo/schedule types, and validation helpers for worker profiles.

All canonical keys and skill labels match:
- ``docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md``
- ``docs/BACKEND_STEP_3_MONGODB_SCHEMA_DESIGN.md``
"""

from __future__ import annotations

import math
import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .user import PyObjectIdStr, UserLocation

_TIME_HHMM_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

LocationZone = Literal["Urban", "Semi-Urban", "Rural"]
VerificationStatus = Literal["pending", "verified", "rejected", "suspended"]
HelperWorkflowType = Literal["customer_to_helper", "provider_to_helper"]

# Approved canonical categories for skilled service providers (customer_to_provider)
SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL: dict[str, str] = {
    "electrician": "Electrician",
    "plumber": "Plumber",
    "carpenter": "Carpenter",
    "painter": "Painter",
    "ac_technician": "AC Technician",
    "cleaning_service": "Cleaning Service",
}
SERVICE_PROVIDER_CATEGORY_KEYS: tuple[str, ...] = tuple(
    SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL.keys()
)
ServiceProviderCategoryKey = Literal[
    "electrician",
    "plumber",
    "carpenter",
    "painter",
    "ac_technician",
    "cleaning_service",
]

# Approved canonical helper categories / skills (customer_to_helper & provider_to_helper)
HELPER_SKILL_KEY_TO_LABEL: dict[str, str] = {
    "cleaning_assistance": "Cleaning Assistance",
    "loading_and_unloading": "Loading and Unloading",
    "general_labour": "General Labour",
    "furniture_moving": "Furniture Moving",
    "gardening": "Gardening",
    "construction_assistance": "Construction Assistance",
    "painting_assistance": "Painting Assistance",
    "electrical_assistance": "Electrical Assistance",
    "plumbing_assistance": "Plumbing Assistance",
    "event_setup": "Event Setup",
    "packing_assistance": "Packing Assistance",
}
HELPER_SKILL_LABEL_TO_KEY: dict[str, str] = {
    label: key for key, label in HELPER_SKILL_KEY_TO_LABEL.items()
}
HELPER_SKILL_KEYS: tuple[str, ...] = tuple(HELPER_SKILL_KEY_TO_LABEL.keys())
HELPER_SKILL_LABELS: tuple[str, ...] = tuple(HELPER_SKILL_KEY_TO_LABEL.values())

HelperSkillKey = Literal[
    "cleaning_assistance",
    "loading_and_unloading",
    "general_labour",
    "furniture_moving",
    "gardening",
    "construction_assistance",
    "painting_assistance",
    "electrical_assistance",
    "plumbing_assistance",
    "event_setup",
    "packing_assistance",
]
HelperSkillLabel = Literal[
    "Cleaning Assistance",
    "Loading and Unloading",
    "General Labour",
    "Furniture Moving",
    "Gardening",
    "Construction Assistance",
    "Painting Assistance",
    "Electrical Assistance",
    "Plumbing Assistance",
    "Event Setup",
    "Packing Assistance",
]


def normalize_required_text(value: object, field_name: str, min_length: int, max_length: int) -> str:
    """Trim and collapse internal whitespace in required short text fields."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    cleaned = " ".join(value.strip().split())
    if len(cleaned) < min_length or len(cleaned) > max_length:
        raise ValueError(
            f"{field_name} must be between {min_length} and {max_length} characters."
        )
    return cleaned


def normalize_optional_text(value: object, field_name: str, max_length: int) -> str | None:
    """Normalize optional text, collapsing blank strings to None."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    cleaned = " ".join(value.strip().split())
    if not cleaned:
        return None
    if len(cleaned) > max_length:
        raise ValueError(f"{field_name} exceeds maximum length of {max_length} characters.")
    return cleaned


def deduplicate_preserving_order(items: list[str]) -> list[str]:
    """Deduplicate string items while preserving original sequence order."""
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def reject_bool_numeric(value: object) -> object:
    """Prevent Python booleans from silently coercing into int/float fields."""
    if isinstance(value, bool):
        raise ValueError("Boolean is not valid for numeric fields.")
    return value


def ensure_finite_float(value: float | None) -> float | None:
    """Reject NaN or infinite float values."""
    if value is not None and not math.isfinite(value):
        raise ValueError("Numeric field must be finite.")
    return value


class GeoJsonPoint(BaseModel):
    """Pure GeoJSON Point ([longitude, latitude]) delegating validation to UserLocation."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["Point"] = "Point"
    coordinates: tuple[float, float]

    @field_validator("coordinates", mode="before")
    @classmethod
    def reject_bool_coordinates(cls, value: object) -> object:
        if isinstance(value, (list, tuple)) and any(isinstance(item, bool) for item in value):
            raise ValueError("Coordinates must contain numeric values, not booleans.")
        return value

    @field_validator("coordinates")
    @classmethod
    def validate_coordinates(cls, coords: tuple[float, float]) -> tuple[float, float]:
        return UserLocation.validate_coordinates(coords)


class WeeklyScheduleSlot(BaseModel):
    """Single day availability window stored in profile weekly_schedule."""

    model_config = ConfigDict(extra="forbid")

    day_of_week: int = Field(..., ge=0, le=6)
    start_time: str
    end_time: str
    is_off: bool = False

    @field_validator("day_of_week", mode="before")
    @classmethod
    def reject_bool_day(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("start_time", "end_time", mode="before")
    @classmethod
    def validate_hhmm(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Schedule time must be a string in 'HH:MM' format.")
        cleaned = value.strip()
        if not _TIME_HHMM_PATTERN.fullmatch(cleaned):
            raise ValueError("Schedule time must use 24-hour 'HH:MM' format.")
        return cleaned

    @model_validator(mode="after")
    def validate_window_order(self) -> "WeeklyScheduleSlot":
        if not self.is_off and self.start_time >= self.end_time:
            raise ValueError("start_time must be earlier than end_time when working day is active.")
        return self


def validate_weekly_schedule(slots: list[WeeklyScheduleSlot]) -> list[WeeklyScheduleSlot]:
    """Ensure weekly_schedule contains at most 7 entries with unique day_of_week values."""
    if len(slots) > 7:
        raise ValueError("weekly_schedule cannot contain more than 7 entries.")
    days = [slot.day_of_week for slot in slots]
    if len(days) != len(set(days)):
        raise ValueError("weekly_schedule cannot contain duplicate day_of_week values.")
    return slots


class WorkerProfileResponseBase(BaseModel):
    """Shared system, availability, workload, and cold-start-nullable metric fields."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    user_id: PyObjectIdStr
    experience_years: float = Field(..., ge=0.0, le=50.0)
    verification_status: VerificationStatus = "pending"
    location: GeoJsonPoint
    city: str
    locality: str | None = None
    location_zone: LocationZone
    service_radius_km: float = Field(default=15.0, ge=1.0, le=100.0)
    is_available: bool = True
    weekly_schedule: list[WeeklyScheduleSlot] = Field(default_factory=list)
    current_workload: int = Field(default=0, ge=0, le=50)
    max_active_workload: int = Field(..., ge=1, le=50)
    completed_jobs_count: int = Field(default=0, ge=0)
    cancelled_jobs_count: int = Field(default=0, ge=0)
    rating_average: float | None = Field(default=None, ge=1.0, le=5.0)
    rating_count: int = Field(default=0, ge=0)
    completion_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    cancellation_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    avg_response_time_minutes: float | None = Field(default=None, ge=0.0, le=1440.0)
    reliability_score: float | None = Field(default=None, ge=0.0, le=1.0)
    is_deleted: bool = False
    created_at: datetime
    updated_at: datetime

    @field_validator(
        "experience_years",
        "service_radius_km",
        "current_workload",
        "max_active_workload",
        "completed_jobs_count",
        "cancelled_jobs_count",
        "rating_average",
        "rating_count",
        "completion_rate",
        "cancellation_rate",
        "avg_response_time_minutes",
        "reliability_score",
        mode="before",
    )
    @classmethod
    def check_no_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator(
        "experience_years",
        "service_radius_km",
        "rating_average",
        "completion_rate",
        "cancellation_rate",
        "avg_response_time_minutes",
        "reliability_score",
    )
    @classmethod
    def check_finite_floats(cls, value: float | None) -> float | None:
        return ensure_finite_float(value)

    @field_validator("city", mode="before")
    @classmethod
    def validate_city(cls, value: object) -> str:
        return normalize_required_text(value, field_name="city", min_length=1, max_length=100)

    @field_validator("locality", mode="before")
    @classmethod
    def validate_locality(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="locality", max_length=100)

    @field_validator("weekly_schedule")
    @classmethod
    def check_weekly_schedule(cls, slots: list[WeeklyScheduleSlot]) -> list[WeeklyScheduleSlot]:
        return validate_weekly_schedule(slots)

    @model_validator(mode="after")
    def validate_operational_consistency(self) -> "WorkerProfileResponseBase":
        if self.current_workload > self.max_active_workload:
            raise ValueError("current_workload cannot exceed max_active_workload.")
        if self.rating_count == 0 and self.rating_average is not None:
            raise ValueError("rating_average must be null when rating_count is 0.")
        if self.rating_count > 0 and self.rating_average is None:
            raise ValueError("rating_average must be provided when rating_count > 0.")
        return self
