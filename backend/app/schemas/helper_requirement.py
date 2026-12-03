"""Pydantic v2 request and response schemas for ``helper_requirements``."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from .booking import RequesterRole
from .service_request import (
    WORKFLOW_ALLOWED_KEY_TO_LABEL,
    ServiceRequestAddress,
    ServiceRequestPriceRangeEstimate,
    TaskComplexity,
    UrgencyLevel,
    resolve_and_validate_workflow_category,
)
from .user import PyObjectIdStr
from .worker_common import (
    HELPER_SKILL_KEY_TO_LABEL,
    HELPER_SKILL_LABEL_TO_KEY,
    GeoJsonPoint,
    HelperWorkflowType,
    deduplicate_preserving_order,
    ensure_finite_float,
    normalize_required_text,
    reject_bool_numeric,
)

HelperRequirementStatus = Literal[
    "open",
    "partially_filled",
    "filled",
    "in_progress",
    "completed",
    "cancelled",
    "expired",
]

_HELPER_UPDATE_ALLOWED_KEYS: dict[str, str] = dict(HELPER_SKILL_KEY_TO_LABEL)
_HELPER_UPDATE_ALLOWED_LABELS: dict[str, str] = dict(HELPER_SKILL_LABEL_TO_KEY)


def _validate_helper_additional_skills(
    skills: list[str],
    *,
    workflow_type: HelperWorkflowType | None,
    primary_key: str | None,
) -> list[str]:
    """Validate optional additional canonical helper skill keys without inventing aliases."""
    cleaned: list[str] = []
    for item in skills:
        stripped = item.strip()
        if not stripped:
            raise ValueError("additional_skill_keys cannot contain empty strings.")
        cleaned.append(stripped)
    deduped = deduplicate_preserving_order(cleaned)
    allowed = (
        WORKFLOW_ALLOWED_KEY_TO_LABEL[workflow_type]
        if workflow_type is not None
        else _HELPER_UPDATE_ALLOWED_KEYS
    )
    for key in deduped:
        if key not in allowed:
            scope = f"workflow '{workflow_type}'" if workflow_type is not None else "helper_requirements"
            raise ValueError(f"additional_skill_keys entry '{key}' is not valid for {scope}.")
    if primary_key is not None:
        deduped = [key for key in deduped if key != primary_key]
    return deduped


def _resolve_helper_update_skill(
    skill_key: str | None,
    skill_label: str | None,
) -> tuple[str | None, str | None]:
    """Validate canonical helper skill pair when workflow_type is omitted during partial update."""
    if skill_key is None and skill_label is None:
        return None, None
    if skill_key is not None and skill_key not in _HELPER_UPDATE_ALLOWED_KEYS:
        raise ValueError(f"Unsupported required_skill_key '{skill_key}'.")
    if skill_label is not None and skill_label not in _HELPER_UPDATE_ALLOWED_LABELS:
        raise ValueError(f"Unsupported required_skill_label '{skill_label}'.")

    if skill_key is not None and skill_label is None:
        return skill_key, _HELPER_UPDATE_ALLOWED_KEYS[skill_key]
    if skill_label is not None and skill_key is None:
        return _HELPER_UPDATE_ALLOWED_LABELS[skill_label], skill_label

    assert skill_key is not None and skill_label is not None
    if _HELPER_UPDATE_ALLOWED_KEYS[skill_key] != skill_label:
        raise ValueError(
            "required_skill_key and required_skill_label refer to different helper skills."
        )
    return skill_key, skill_label


class HelperRequirementCreateRequest(BaseModel):
    """Client creation payload for multi-helper postings (``customer_to_helper`` or ``provider_to_helper``)."""

    model_config = ConfigDict(extra="forbid")

    workflow_type: HelperWorkflowType
    source_service_request_id: PyObjectIdStr | None = None
    parent_booking_id: PyObjectIdStr | None = None
    title: str
    description: str
    required_skill_key: str | None = None
    required_skill_label: str | None = None
    additional_skill_keys: list[str] = Field(default_factory=list)
    number_of_workers: int = Field(..., ge=1, le=50)
    task_complexity: TaskComplexity
    expected_duration_hours: float = Field(..., gt=0.0, le=72.0)
    urgency: UrgencyLevel
    material_required: bool
    location: GeoJsonPoint
    address: ServiceRequestAddress
    scheduled_start: datetime
    scheduled_end: datetime
    application_deadline: datetime | None = None

    @field_validator("number_of_workers", "expected_duration_hours", mode="before")
    @classmethod
    def reject_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("expected_duration_hours")
    @classmethod
    def check_finite_duration(cls, value: float) -> float:
        checked = ensure_finite_float(value)
        assert checked is not None
        return checked

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> str:
        return normalize_required_text(value, field_name="title", min_length=5, max_length=150)

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str:
        return normalize_required_text(
            value, field_name="description", min_length=10, max_length=2000
        )

    @model_validator(mode="after")
    def validate_requirement_create(self) -> "HelperRequirementCreateRequest":
        if self.scheduled_end <= self.scheduled_start:
            raise ValueError("scheduled_end must be after scheduled_start.")
        if self.application_deadline is not None and self.application_deadline > self.scheduled_start:
            raise ValueError("application_deadline must be on or before scheduled_start.")

        if self.workflow_type == "customer_to_helper" and self.parent_booking_id is not None:
            raise ValueError("parent_booking_id is valid only for provider_to_helper.")
        if self.workflow_type == "provider_to_helper" and self.source_service_request_id is not None:
            raise ValueError("source_service_request_id is valid only for customer_to_helper.")

        if self.required_skill_key is None and self.required_skill_label is None:
            raise ValueError(
                "Either required_skill_key or required_skill_label must be provided."
            )

        key, label = resolve_and_validate_workflow_category(
            self.workflow_type,
            self.required_skill_key.strip() if self.required_skill_key else None,
            self.required_skill_label.strip() if self.required_skill_label else None,
        )
        self.required_skill_key = key
        self.required_skill_label = label
        self.additional_skill_keys = _validate_helper_additional_skills(
            self.additional_skill_keys,
            workflow_type=self.workflow_type,
            primary_key=key,
        )
        return self


class HelperRequirementUpdateRequest(BaseModel):
    """Client-mutable update payload for an existing helper requirement.

    System-managed fields (``requester_id``, ``requester_role``, ``workflow_type``,
    ``source_service_request_id``, ``parent_booking_id``, ``filled_workers_count``,
    ``status``, ``price_range_estimate``, ``is_deleted``, timestamps) are forbidden.
    """

    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    description: str | None = None
    required_skill_key: str | None = None
    required_skill_label: str | None = None
    additional_skill_keys: list[str] | None = None
    number_of_workers: int | None = Field(default=None, ge=1, le=50)
    task_complexity: TaskComplexity | None = None
    expected_duration_hours: float | None = Field(default=None, gt=0.0, le=72.0)
    urgency: UrgencyLevel | None = None
    material_required: bool | None = None
    location: GeoJsonPoint | None = None
    address: ServiceRequestAddress | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    application_deadline: datetime | None = None

    @field_validator("number_of_workers", "expected_duration_hours", mode="before")
    @classmethod
    def reject_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("expected_duration_hours")
    @classmethod
    def check_finite_duration(cls, value: float | None) -> float | None:
        return ensure_finite_float(value)

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> str | None:
        if value is None:
            return None
        return normalize_required_text(value, field_name="title", min_length=5, max_length=150)

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str | None:
        if value is None:
            return None
        return normalize_required_text(
            value, field_name="description", min_length=10, max_length=2000
        )

    @model_validator(mode="after")
    def validate_update_payload(self) -> "HelperRequirementUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one updatable field must be provided.")
        non_nullable = {
            "title",
            "description",
            "required_skill_key",
            "required_skill_label",
            "additional_skill_keys",
            "number_of_workers",
            "task_complexity",
            "expected_duration_hours",
            "urgency",
            "material_required",
            "location",
            "address",
            "scheduled_start",
            "scheduled_end",
        }
        for field_name in self.model_fields_set & non_nullable:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be set to null.")

        key, label = _resolve_helper_update_skill(
            self.required_skill_key.strip() if self.required_skill_key else None,
            self.required_skill_label.strip() if self.required_skill_label else None,
        )
        self.required_skill_key = key
        self.required_skill_label = label

        if self.additional_skill_keys is not None:
            self.additional_skill_keys = _validate_helper_additional_skills(
                self.additional_skill_keys,
                workflow_type=None,
                primary_key=key,
            )

        if (
            self.scheduled_start is not None
            and self.scheduled_end is not None
            and self.scheduled_end <= self.scheduled_start
        ):
            raise ValueError("scheduled_end must be after scheduled_start.")
        if (
            self.application_deadline is not None
            and self.scheduled_start is not None
            and self.application_deadline > self.scheduled_start
        ):
            raise ValueError("application_deadline must be on or before scheduled_start.")
        return self


class HelperRequirementResponse(BaseModel):
    """Full API/DB response schema for ``helper_requirements``."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    workflow_type: HelperWorkflowType
    requester_id: PyObjectIdStr
    requester_role: RequesterRole
    source_service_request_id: PyObjectIdStr | None = None
    parent_booking_id: PyObjectIdStr | None = None
    title: str
    description: str
    required_skill_key: str
    required_skill_label: str
    additional_skill_keys: list[str] = Field(default_factory=list)
    number_of_workers: int = Field(..., ge=1, le=50)
    filled_workers_count: int = Field(default=0, ge=0, le=50)
    task_complexity: TaskComplexity
    expected_duration_hours: float = Field(..., gt=0.0, le=72.0)
    urgency: UrgencyLevel
    material_required: bool
    location: GeoJsonPoint
    address: ServiceRequestAddress
    scheduled_start: datetime
    scheduled_end: datetime
    application_deadline: datetime | None = None
    status: HelperRequirementStatus
    price_range_estimate: ServiceRequestPriceRangeEstimate | None = None
    is_deleted: bool = False
    created_at: datetime
    updated_at: datetime

    @field_validator(
        "number_of_workers", "filled_workers_count", "expected_duration_hours", mode="before"
    )
    @classmethod
    def reject_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("expected_duration_hours")
    @classmethod
    def check_finite_duration(cls, value: float) -> float:
        checked = ensure_finite_float(value)
        assert checked is not None
        return checked

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> str:
        return normalize_required_text(value, field_name="title", min_length=5, max_length=150)

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str:
        return normalize_required_text(
            value, field_name="description", min_length=10, max_length=2000
        )

    @model_validator(mode="after")
    def validate_requirement_response(self) -> "HelperRequirementResponse":
        if self.filled_workers_count > self.number_of_workers:
            raise ValueError("filled_workers_count cannot exceed number_of_workers.")
        if self.scheduled_end <= self.scheduled_start:
            raise ValueError("scheduled_end must be after scheduled_start.")
        if self.application_deadline is not None and self.application_deadline > self.scheduled_start:
            raise ValueError("application_deadline must be on or before scheduled_start.")

        if self.workflow_type == "customer_to_helper":
            if self.requester_role != "customer":
                raise ValueError("customer_to_helper requester_role must be 'customer'.")
            if self.parent_booking_id is not None:
                raise ValueError("parent_booking_id is valid only for provider_to_helper.")
        else:
            if self.requester_role != "provider":
                raise ValueError("provider_to_helper requester_role must be 'provider'.")
            if self.source_service_request_id is not None:
                raise ValueError("source_service_request_id is valid only for customer_to_helper.")

        key, label = resolve_and_validate_workflow_category(
            self.workflow_type,
            self.required_skill_key.strip(),
            self.required_skill_label.strip(),
        )
        assert key is not None and label is not None
        self.required_skill_key = key
        self.required_skill_label = label
        self.additional_skill_keys = _validate_helper_additional_skills(
            self.additional_skill_keys,
            workflow_type=self.workflow_type,
            primary_key=key,
        )
        return self


HelperRequirement = HelperRequirementResponse
