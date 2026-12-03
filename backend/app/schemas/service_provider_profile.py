"""Pydantic v2 request and response schemas for ``service_provider_profiles``."""

from __future__ import annotations

from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from .user import PyObjectIdStr
from .worker_common import (
    GeoJsonPoint,
    LocationZone,
    ServiceProviderCategoryKey,
    WeeklyScheduleSlot,
    WorkerProfileResponseBase,
    deduplicate_preserving_order,
    ensure_finite_float,
    normalize_optional_text,
    normalize_required_text,
    reject_bool_numeric,
    validate_weekly_schedule,
)


def _normalize_provider_skills(value: object) -> list[str]:
    """Validate and deduplicate non-empty provider skill tags."""
    if not isinstance(value, list) or not value:
        raise ValueError("skills must contain at least one non-empty skill tag.")
    cleaned = [
        normalize_required_text(item, field_name="skill", min_length=2, max_length=100)
        for item in value
    ]
    return deduplicate_preserving_order(cleaned)


class ServiceProviderProfileCreateRequest(BaseModel):
    """Client onboarding payload for creating a Service Provider profile.

    System-managed fields (``verification_status``, ``current_workload``,
    completed/cancelled counters, ratings, response/reliability metrics,
    and timestamps) are intentionally excluded.
    """

    model_config = ConfigDict(extra="forbid")

    primary_category_key: ServiceProviderCategoryKey
    category_keys: list[ServiceProviderCategoryKey] = Field(..., min_length=1)
    skills: list[str] = Field(..., min_length=1)
    bio: str | None = None
    experience_years: float = Field(..., ge=0.0, le=50.0)
    location: GeoJsonPoint
    city: str
    locality: str | None = None
    location_zone: LocationZone
    service_radius_km: float = Field(default=15.0, ge=1.0, le=100.0)
    is_available: bool = True
    weekly_schedule: list[WeeklyScheduleSlot] = Field(default_factory=list)
    max_active_workload: int = Field(default=3, ge=1, le=50)

    @field_validator("experience_years", "service_radius_km", "max_active_workload", mode="before")
    @classmethod
    def check_no_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("experience_years", "service_radius_km")
    @classmethod
    def check_finite_floats(cls, value: float) -> float:
        checked = ensure_finite_float(value)
        assert checked is not None
        return checked

    @field_validator("category_keys")
    @classmethod
    def dedupe_categories(
        cls, keys: list[ServiceProviderCategoryKey]
    ) -> list[ServiceProviderCategoryKey]:
        return deduplicate_preserving_order(list(keys))  # type: ignore[return-value]

    @field_validator("skills", mode="before")
    @classmethod
    def validate_skills(cls, value: object) -> list[str]:
        return _normalize_provider_skills(value)

    @field_validator("bio", mode="before")
    @classmethod
    def validate_bio(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="bio", max_length=1000)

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
    def check_schedule(cls, slots: list[WeeklyScheduleSlot]) -> list[WeeklyScheduleSlot]:
        return validate_weekly_schedule(slots)

    @model_validator(mode="after")
    def validate_primary_in_categories(self) -> "ServiceProviderProfileCreateRequest":
        if self.primary_category_key not in self.category_keys:
            raise ValueError("primary_category_key must be present in category_keys.")
        return self


class ServiceProviderProfileUpdateRequest(BaseModel):
    """Client-mutable update payload for a Service Provider profile.

    Excludes ``user_id``, ``verification_status``, ``current_workload``,
    derived reliability/rating metrics, and deletion/audit timestamps.
    """

    model_config = ConfigDict(extra="forbid")

    primary_category_key: ServiceProviderCategoryKey | None = None
    category_keys: list[ServiceProviderCategoryKey] | None = None
    skills: list[str] | None = None
    bio: str | None = None
    experience_years: float | None = Field(default=None, ge=0.0, le=50.0)
    location: GeoJsonPoint | None = None
    city: str | None = None
    locality: str | None = None
    location_zone: LocationZone | None = None
    service_radius_km: float | None = Field(default=None, ge=1.0, le=100.0)
    is_available: bool | None = None
    weekly_schedule: list[WeeklyScheduleSlot] | None = None
    max_active_workload: int | None = Field(default=None, ge=1, le=50)

    @field_validator("experience_years", "service_radius_km", "max_active_workload", mode="before")
    @classmethod
    def check_no_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("experience_years", "service_radius_km")
    @classmethod
    def check_finite_floats(cls, value: float | None) -> float | None:
        return ensure_finite_float(value)

    @field_validator("category_keys")
    @classmethod
    def validate_category_keys(
        cls, keys: list[ServiceProviderCategoryKey] | None
    ) -> list[ServiceProviderCategoryKey] | None:
        if keys is None:
            return None
        if not keys:
            raise ValueError("category_keys must contain at least one canonical category.")
        return deduplicate_preserving_order(list(keys))  # type: ignore[return-value]

    @field_validator("skills", mode="before")
    @classmethod
    def validate_skills(cls, value: object) -> list[str] | None:
        if value is None:
            return None
        return _normalize_provider_skills(value)

    @field_validator("bio", mode="before")
    @classmethod
    def validate_bio(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="bio", max_length=1000)

    @field_validator("city", mode="before")
    @classmethod
    def validate_city(cls, value: object) -> str | None:
        if value is None:
            return None
        return normalize_required_text(value, field_name="city", min_length=1, max_length=100)

    @field_validator("locality", mode="before")
    @classmethod
    def validate_locality(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="locality", max_length=100)

    @field_validator("weekly_schedule")
    @classmethod
    def check_schedule(
        cls, slots: list[WeeklyScheduleSlot] | None
    ) -> list[WeeklyScheduleSlot] | None:
        if slots is None:
            return None
        return validate_weekly_schedule(slots)

    @model_validator(mode="after")
    def validate_update_payload(self) -> "ServiceProviderProfileUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one updatable field must be provided.")
        non_nullable = {
            "primary_category_key",
            "category_keys",
            "skills",
            "experience_years",
            "location",
            "city",
            "location_zone",
            "service_radius_km",
            "is_available",
            "weekly_schedule",
            "max_active_workload",
        }
        for field_name in self.model_fields_set & non_nullable:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be set to null.")
        if (
            self.primary_category_key is not None
            and self.category_keys is not None
            and self.primary_category_key not in self.category_keys
        ):
            raise ValueError("primary_category_key must be present in category_keys.")
        return self


class ServiceProviderProfileResponse(WorkerProfileResponseBase):
    """Full API/DB response schema for ``service_provider_profiles``."""

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    primary_category_key: ServiceProviderCategoryKey
    category_keys: list[ServiceProviderCategoryKey] = Field(..., min_length=1)
    skills: list[str] = Field(..., min_length=1)
    bio: str | None = None
    max_active_workload: int = Field(default=3, ge=1, le=50)

    @field_validator("category_keys")
    @classmethod
    def dedupe_categories(
        cls, keys: list[ServiceProviderCategoryKey]
    ) -> list[ServiceProviderCategoryKey]:
        return deduplicate_preserving_order(list(keys))  # type: ignore[return-value]

    @field_validator("skills", mode="before")
    @classmethod
    def validate_skills(cls, value: object) -> list[str]:
        return _normalize_provider_skills(value)

    @field_validator("bio", mode="before")
    @classmethod
    def validate_bio(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="bio", max_length=1000)

    @model_validator(mode="after")
    def validate_provider_categories(self) -> "ServiceProviderProfileResponse":
        if self.primary_category_key not in self.category_keys:
            raise ValueError("primary_category_key must be present in category_keys.")
        return self


ServiceProviderProfile = ServiceProviderProfileResponse
