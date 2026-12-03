"""Pydantic v2 request and response schemas for ``helper_profiles``."""

from __future__ import annotations

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from .user import PyObjectIdStr
from .worker_common import (
    HELPER_SKILL_KEY_TO_LABEL,
    HELPER_SKILL_LABEL_TO_KEY,
    GeoJsonPoint,
    HelperSkillKey,
    HelperSkillLabel,
    HelperWorkflowType,
    LocationZone,
    WeeklyScheduleSlot,
    WorkerProfileResponseBase,
    deduplicate_preserving_order,
    ensure_finite_float,
    normalize_optional_text,
    normalize_required_text,
    reject_bool_numeric,
    validate_weekly_schedule,
)


def _sync_and_validate_helper_skills(
    skills: list[HelperSkillLabel] | None,
    skill_keys: list[HelperSkillKey] | None,
    *,
    require_at_least_one: bool,
) -> tuple[list[HelperSkillLabel] | None, list[HelperSkillKey] | None]:
    """Validate canonical helper skill labels and keys without inventing aliases."""
    if skills is None and skill_keys is None:
        if require_at_least_one:
            raise ValueError("At least one canonical helper skill or skill_key must be provided.")
        return None, None

    if skills is not None:
        skills = deduplicate_preserving_order(list(skills))  # type: ignore[assignment]
        if not skills:
            raise ValueError("skills must contain at least one canonical helper skill.")
    if skill_keys is not None:
        skill_keys = deduplicate_preserving_order(list(skill_keys))  # type: ignore[assignment]
        if not skill_keys:
            raise ValueError("skill_keys must contain at least one canonical helper skill key.")

    if skills is not None and skill_keys is None:
        derived_keys = [HELPER_SKILL_LABEL_TO_KEY[label] for label in skills]
        return skills, derived_keys  # type: ignore[return-value]

    if skill_keys is not None and skills is None:
        derived_labels = [HELPER_SKILL_KEY_TO_LABEL[key] for key in skill_keys]
        return derived_labels, skill_keys  # type: ignore[return-value]

    assert skills is not None and skill_keys is not None
    expected_keys = {HELPER_SKILL_LABEL_TO_KEY[label] for label in skills}
    if expected_keys != set(skill_keys):
        raise ValueError("skills and skill_keys must map to the exact same canonical helper skills.")
    return skills, skill_keys


class HelperProfileCreateRequest(BaseModel):
    """Client onboarding payload for creating a Helper profile.

    Excludes ``verification_status``, ``current_workload``, historical metrics,
    and audit timestamps. Supports supplying canonical ``skills``,
    ``skill_keys``, or both (validated against each other).
    """

    model_config = ConfigDict(extra="forbid")

    skills: list[HelperSkillLabel] | None = None
    skill_keys: list[HelperSkillKey] | None = None
    preferred_workflows: list[HelperWorkflowType] = Field(
        default_factory=lambda: ["customer_to_helper", "provider_to_helper"],
        min_length=1,
    )
    experience_years: float = Field(..., ge=0.0, le=50.0)
    location: GeoJsonPoint
    city: str
    locality: str | None = None
    location_zone: LocationZone
    service_radius_km: float = Field(default=15.0, ge=1.0, le=100.0)
    is_available: bool = True
    weekly_schedule: list[WeeklyScheduleSlot] = Field(default_factory=list)
    max_active_workload: int = Field(default=4, ge=1, le=50)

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

    @field_validator("preferred_workflows")
    @classmethod
    def dedupe_workflows(
        cls, workflows: list[HelperWorkflowType]
    ) -> list[HelperWorkflowType]:
        return deduplicate_preserving_order(list(workflows))  # type: ignore[return-value]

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
    def validate_and_sync_skills(self) -> "HelperProfileCreateRequest":
        synced_skills, synced_keys = _sync_and_validate_helper_skills(
            self.skills, self.skill_keys, require_at_least_one=True
        )
        self.skills = synced_skills
        self.skill_keys = synced_keys
        return self


class HelperProfileUpdateRequest(BaseModel):
    """Client-mutable update payload for a Helper profile.

    Excludes ``user_id``, ``verification_status``, ``current_workload``,
    completed/cancelled counts, rating/reliability metrics, and timestamps.
    """

    model_config = ConfigDict(extra="forbid")

    skills: list[HelperSkillLabel] | None = None
    skill_keys: list[HelperSkillKey] | None = None
    preferred_workflows: list[HelperWorkflowType] | None = None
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

    @field_validator("preferred_workflows")
    @classmethod
    def validate_workflows(
        cls, workflows: list[HelperWorkflowType] | None
    ) -> list[HelperWorkflowType] | None:
        if workflows is None:
            return None
        if not workflows:
            raise ValueError("preferred_workflows must contain at least one helper workflow.")
        return deduplicate_preserving_order(list(workflows))  # type: ignore[return-value]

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
    def validate_update_payload(self) -> "HelperProfileUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one updatable field must be provided.")
        non_nullable = {
            "skills",
            "skill_keys",
            "preferred_workflows",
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

        synced_skills, synced_keys = _sync_and_validate_helper_skills(
            self.skills, self.skill_keys, require_at_least_one=False
        )
        self.skills = synced_skills
        self.skill_keys = synced_keys
        return self


class HelperProfileResponse(WorkerProfileResponseBase):
    """Full API/DB response schema for ``helper_profiles``."""

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    skills: list[HelperSkillLabel] = Field(..., min_length=1)
    skill_keys: list[HelperSkillKey] = Field(..., min_length=1)
    preferred_workflows: list[HelperWorkflowType] = Field(
        default_factory=lambda: ["customer_to_helper", "provider_to_helper"],
        min_length=1,
    )
    max_active_workload: int = Field(default=4, ge=1, le=50)

    @field_validator("preferred_workflows")
    @classmethod
    def dedupe_workflows(
        cls, workflows: list[HelperWorkflowType]
    ) -> list[HelperWorkflowType]:
        return deduplicate_preserving_order(list(workflows))  # type: ignore[return-value]

    @model_validator(mode="after")
    def validate_helper_skills(self) -> "HelperProfileResponse":
        synced_skills, synced_keys = _sync_and_validate_helper_skills(
            self.skills, self.skill_keys, require_at_least_one=True
        )
        assert synced_skills is not None and synced_keys is not None
        self.skills = synced_skills
        self.skill_keys = synced_keys
        return self


HelperProfile = HelperProfileResponse
