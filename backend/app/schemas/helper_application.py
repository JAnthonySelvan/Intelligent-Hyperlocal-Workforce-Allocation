"""Pydantic v2 request and response schemas for ``helper_applications``."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from .user import PyObjectIdStr
from .worker_common import ensure_finite_float, normalize_optional_text, normalize_required_text, reject_bool_numeric

HelperApplicationInitiatorType = Literal["helper_applied", "requester_invited"]
HelperApplicationStatus = Literal[
    "pending",
    "invited",
    "shortlisted",
    "accepted",
    "rejected",
    "withdrawn",
    "cancelled",
    "expired",
]
HelperApplicationTransitionTargetStatus = Literal[
    "shortlisted",
    "accepted",
    "rejected",
    "withdrawn",
    "cancelled",
    "expired",
]

_PRE_ACCEPTANCE_APPLICATION_STATUSES: frozenset[str] = frozenset(
    {"pending", "invited", "shortlisted", "rejected", "withdrawn", "expired"}
)


class HelperApplicationMatchSnapshot(BaseModel):
    """Point-in-time suitability snapshot captured during helper apply/invite."""

    model_config = ConfigDict(extra="forbid")

    deterministic_skill_match: float = Field(..., ge=0.0, le=1.0)
    distance_km: float = Field(..., ge=0.0, le=100.0)
    suitability_probability: float | None = Field(default=None, ge=0.0, le=1.0)
    suitability_label: Literal[0, 1] | None = None
    explanation_factors: list[str] = Field(default_factory=list)
    model3_version: str | None = None

    @field_validator(
        "deterministic_skill_match",
        "distance_km",
        "suitability_probability",
        "suitability_label",
        mode="before",
    )
    @classmethod
    def reject_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("deterministic_skill_match", "distance_km", "suitability_probability")
    @classmethod
    def check_finite_floats(cls, value: float | None) -> float | None:
        return ensure_finite_float(value)

    @field_validator("model3_version", mode="before")
    @classmethod
    def validate_model_version(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="model3_version", max_length=50)

    @field_validator("explanation_factors")
    @classmethod
    def validate_factors(cls, factors: list[str]) -> list[str]:
        return [
            normalize_required_text(item, field_name="explanation_factor", min_length=1, max_length=200)
            for item in factors
        ]


class HelperApplicationCreateRequest(BaseModel):
    """Client payload to apply to a requirement or invite a helper."""

    model_config = ConfigDict(extra="forbid")

    requirement_id: PyObjectIdStr
    initiator_type: HelperApplicationInitiatorType
    helper_id: PyObjectIdStr | None = None
    helper_profile_id: PyObjectIdStr | None = None
    cover_note: str | None = None

    @field_validator("cover_note", mode="before")
    @classmethod
    def validate_cover_note(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="cover_note", max_length=500)

    @model_validator(mode="after")
    def validate_initiator_targets(self) -> "HelperApplicationCreateRequest":
        if self.initiator_type == "requester_invited" and self.helper_id is None:
            raise ValueError("helper_id is required when initiator_type is 'requester_invited'.")
        if self.initiator_type == "helper_applied" and (
            self.helper_id is not None or self.helper_profile_id is not None
        ):
            raise ValueError(
                "helper_id and helper_profile_id must not be client-specified when initiator_type is 'helper_applied'."
            )
        return self


class HelperApplicationStatusUpdateRequest(BaseModel):
    """Client/actor payload for application/invitation status transitions."""

    model_config = ConfigDict(extra="forbid")

    status: HelperApplicationTransitionTargetStatus


class HelperApplicationResponse(BaseModel):
    """Full API/DB response schema for ``helper_applications``."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    requirement_id: PyObjectIdStr
    requester_id: PyObjectIdStr
    helper_id: PyObjectIdStr
    helper_profile_id: PyObjectIdStr
    initiator_type: HelperApplicationInitiatorType
    cover_note: str | None = None
    status: HelperApplicationStatus
    match_snapshot: HelperApplicationMatchSnapshot | None = None
    responded_at: datetime | None = None
    booking_id: PyObjectIdStr | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("cover_note", mode="before")
    @classmethod
    def validate_cover_note(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="cover_note", max_length=500)

    @model_validator(mode="after")
    def validate_application_document(self) -> "HelperApplicationResponse":
        if self.requester_id == self.helper_id:
            raise ValueError("requester_id and helper_id must belong to different users.")
        if self.status == "accepted" and self.booking_id is None:
            raise ValueError("booking_id is required when application status is 'accepted'.")
        if self.status in _PRE_ACCEPTANCE_APPLICATION_STATUSES and self.booking_id is not None:
            raise ValueError(
                f"booking_id cannot be set when application status is '{self.status}'."
            )
        return self


HelperApplication = HelperApplicationResponse
