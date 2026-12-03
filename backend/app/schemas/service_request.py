"""Pydantic v2 request and response schemas for ``service_requests``.

Canonical taxonomy rules align strictly with:
- ``docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md``
- ``docs/BACKEND_STEP_3_MONGODB_SCHEMA_DESIGN.md``
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from .user import PyObjectIdStr
from .worker_common import (
    HELPER_SKILL_KEY_TO_LABEL,
    SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL,
    GeoJsonPoint,
    LocationZone,
    ensure_finite_float,
    normalize_optional_text,
    normalize_required_text,
    reject_bool_numeric,
)

ServiceRequestWorkflowType = Literal["customer_to_provider", "customer_to_helper"]
WorkflowType = Literal["customer_to_provider", "customer_to_helper", "provider_to_helper"]
TaskComplexity = Literal["Low", "Medium", "High"]
UrgencyLevel = Literal["Normal", "Urgent", "Emergency"]
ServiceRequestStatus = Literal[
    "draft",
    "needs_clarification",
    "out_of_scope",
    "open",
    "provider_selected",
    "booked",
    "cancelled",
    "expired",
]
Model1PredictedCategory = Literal[
    "Electrician",
    "Plumber",
    "Carpenter",
    "Cleaning",
    "Helper",
    "Painter",
    "AC Technician",
    "Out-of-Scope",
]
Model1ClassificationStatus = Literal[
    "classified",
    "ambiguous",
    "potential_multi_service",
    "out_of_scope",
]

# Workflow-scoped canonical categories derived directly from Phase B Step 2
CUSTOMER_TO_PROVIDER_KEY_TO_LABEL: dict[str, str] = dict(SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL)
CUSTOMER_TO_HELPER_KEY_TO_LABEL: dict[str, str] = {
    k: v
    for k, v in HELPER_SKILL_KEY_TO_LABEL.items()
    if k not in {"construction_assistance", "painting_assistance"}
}
PROVIDER_TO_HELPER_KEY_TO_LABEL: dict[str, str] = {
    k: v
    for k, v in HELPER_SKILL_KEY_TO_LABEL.items()
    if k not in {"furniture_moving", "gardening", "packing_assistance"}
}

WORKFLOW_ALLOWED_KEY_TO_LABEL: dict[str, dict[str, str]] = {
    "customer_to_provider": CUSTOMER_TO_PROVIDER_KEY_TO_LABEL,
    "customer_to_helper": CUSTOMER_TO_HELPER_KEY_TO_LABEL,
    "provider_to_helper": PROVIDER_TO_HELPER_KEY_TO_LABEL,
}
SERVICE_REQUEST_ALLOWED_KEY_TO_LABEL: dict[str, str] = {
    **CUSTOMER_TO_PROVIDER_KEY_TO_LABEL,
    **CUSTOMER_TO_HELPER_KEY_TO_LABEL,
}
SERVICE_REQUEST_ALLOWED_LABEL_TO_KEY: dict[str, str] = {
    label: key for key, label in SERVICE_REQUEST_ALLOWED_KEY_TO_LABEL.items()
}

_READY_REQUEST_STATUSES: frozenset[str] = frozenset({"open", "provider_selected", "booked"})
_MODEL1_UNRESOLVED_STATUSES: frozenset[str] = frozenset(
    {"ambiguous", "potential_multi_service", "out_of_scope"}
)
_POSTAL_CODE_PATTERN = re.compile(r"^[A-Za-z0-9 -]{3,20}$")


def resolve_and_validate_workflow_category(
    workflow_type: str,
    canonical_category_key: str | None,
    selected_service_category: str | None,
) -> tuple[str | None, str | None]:
    """Validate and synchronize canonical key and display category for a workflow."""
    if canonical_category_key is None and selected_service_category is None:
        return None, None

    allowed_map = WORKFLOW_ALLOWED_KEY_TO_LABEL.get(workflow_type)
    if allowed_map is None:
        raise ValueError(f"Unsupported workflow_type: {workflow_type}")
    allowed_label_to_key = {label: key for key, label in allowed_map.items()}

    if canonical_category_key is not None and canonical_category_key not in allowed_map:
        raise ValueError(
            f"canonical_category_key '{canonical_category_key}' is not supported for workflow '{workflow_type}'."
        )
    if selected_service_category is not None and selected_service_category not in allowed_label_to_key:
        raise ValueError(
            f"selected_service_category '{selected_service_category}' is not supported for workflow '{workflow_type}'."
        )

    if canonical_category_key is not None and selected_service_category is None:
        return canonical_category_key, allowed_map[canonical_category_key]
    if selected_service_category is not None and canonical_category_key is None:
        return allowed_label_to_key[selected_service_category], selected_service_category

    assert canonical_category_key is not None and selected_service_category is not None
    if allowed_map[canonical_category_key] != selected_service_category:
        raise ValueError(
            "canonical_category_key and selected_service_category refer to different canonical categories."
        )
    return canonical_category_key, selected_service_category


def resolve_service_request_update_category(
    canonical_category_key: str | None,
    selected_service_category: str | None,
) -> tuple[str | None, str | None]:
    """Validate category pair on partial ServiceRequest update (c2p/c2h categories only)."""
    if canonical_category_key is None and selected_service_category is None:
        return None, None
    if (
        canonical_category_key is not None
        and canonical_category_key not in SERVICE_REQUEST_ALLOWED_KEY_TO_LABEL
    ):
        raise ValueError(f"Unsupported canonical_category_key '{canonical_category_key}'.")
    if (
        selected_service_category is not None
        and selected_service_category not in SERVICE_REQUEST_ALLOWED_LABEL_TO_KEY
    ):
        raise ValueError(f"Unsupported selected_service_category '{selected_service_category}'.")

    if canonical_category_key is not None and selected_service_category is None:
        return canonical_category_key, SERVICE_REQUEST_ALLOWED_KEY_TO_LABEL[canonical_category_key]
    if selected_service_category is not None and canonical_category_key is None:
        return (
            SERVICE_REQUEST_ALLOWED_LABEL_TO_KEY[selected_service_category],
            selected_service_category,
        )

    assert canonical_category_key is not None and selected_service_category is not None
    if SERVICE_REQUEST_ALLOWED_KEY_TO_LABEL[canonical_category_key] != selected_service_category:
        raise ValueError(
            "canonical_category_key and selected_service_category refer to different canonical categories."
        )
    return canonical_category_key, selected_service_category


class ServiceRequestAddress(BaseModel):
    """Structured address metadata stored on ``service_requests``."""

    model_config = ConfigDict(extra="forbid")

    city: str
    locality: str | None = None
    postal_code: str | None = None
    street_line: str | None = None
    location_zone: LocationZone

    @field_validator("city", mode="before")
    @classmethod
    def validate_city(cls, value: object) -> str:
        return normalize_required_text(value, field_name="city", min_length=1, max_length=100)

    @field_validator("locality", mode="before")
    @classmethod
    def validate_locality(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="locality", max_length=100)

    @field_validator("street_line", mode="before")
    @classmethod
    def validate_street_line(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="street_line", max_length=200)

    @field_validator("postal_code", mode="before")
    @classmethod
    def validate_postal_code(cls, value: object) -> str | None:
        cleaned = normalize_optional_text(value, field_name="postal_code", max_length=20)
        if cleaned is not None and not _POSTAL_CODE_PATTERN.fullmatch(cleaned):
            raise ValueError("Invalid postal_code format.")
        return cleaned


class ServiceRequestMLClassification(BaseModel):
    """Persisted point-in-time Model 1 classification snapshot."""

    model_config = ConfigDict(extra="forbid")

    predicted_category: Model1PredictedCategory
    confidence: float = Field(..., ge=0.0, le=1.0)
    probabilities: dict[str, float]
    status: Model1ClassificationStatus
    needs_clarification: bool
    secondary_categories: list[str] = Field(default_factory=list)
    clarification_reason: str | None = None
    model_version: str
    classified_at: datetime

    @field_validator("confidence", mode="before")
    @classmethod
    def reject_bool_conf(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("confidence")
    @classmethod
    def check_finite_conf(cls, value: float) -> float:
        checked = ensure_finite_float(value)
        assert checked is not None
        return checked

    @field_validator("probabilities")
    @classmethod
    def validate_probabilities(cls, probs: dict[str, float]) -> dict[str, float]:
        if not probs:
            raise ValueError("probabilities cannot be empty.")
        for label, score in probs.items():
            if isinstance(score, bool) or not isinstance(score, (int, float)):
                raise ValueError(f"Probability for '{label}' must be numeric.")
            checked = ensure_finite_float(float(score))
            assert checked is not None
            if checked < 0.0 or checked > 1.0:
                raise ValueError(f"Probability for '{label}' must be between 0.0 and 1.0.")
        return probs

    @field_validator("model_version", mode="before")
    @classmethod
    def validate_model_version(cls, value: object) -> str:
        return normalize_required_text(
            value, field_name="model_version", min_length=1, max_length=50
        )

    @field_validator("clarification_reason", mode="before")
    @classmethod
    def validate_reason(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="clarification_reason", max_length=500)


class ServiceRequestPriceRangeEstimate(BaseModel):
    """Preliminary Stage 1 INR labour estimate snapshot (non-binding)."""

    model_config = ConfigDict(extra="forbid")

    min_inr: float = Field(..., ge=0.0)
    max_inr: float = Field(..., ge=0.0)
    currency: Literal["INR"] = "INR"
    model_version: str
    data_provenance: Literal["synthetic_training_data"] = "synthetic_training_data"
    calculated_at: datetime

    @field_validator("min_inr", "max_inr", mode="before")
    @classmethod
    def reject_bool_prices(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("min_inr", "max_inr")
    @classmethod
    def check_finite_prices(cls, value: float) -> float:
        checked = ensure_finite_float(value)
        assert checked is not None
        return checked

    @field_validator("model_version", mode="before")
    @classmethod
    def validate_version(cls, value: object) -> str:
        return normalize_required_text(
            value, field_name="model_version", min_length=1, max_length=50
        )

    @model_validator(mode="after")
    def validate_range(self) -> "ServiceRequestPriceRangeEstimate":
        if self.max_inr < self.min_inr:
            raise ValueError("max_inr cannot be less than min_inr.")
        return self


class ServiceRequestCreateRequest(BaseModel):
    """Client creation payload for a service request (customer_to_provider or customer_to_helper)."""

    model_config = ConfigDict(extra="forbid")

    workflow_type: ServiceRequestWorkflowType
    request_text: str | None = None
    canonical_category_key: str | None = None
    selected_service_category: str | None = None
    task_complexity: TaskComplexity
    expected_duration_hours: float = Field(..., gt=0.0, le=72.0)
    number_of_workers: int = Field(default=1, ge=1, le=50)
    urgency: UrgencyLevel
    material_required: bool
    location: GeoJsonPoint
    address: ServiceRequestAddress
    scheduled_start: datetime
    scheduled_end: datetime | None = None

    @field_validator("expected_duration_hours", "number_of_workers", mode="before")
    @classmethod
    def reject_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("expected_duration_hours")
    @classmethod
    def check_finite_duration(cls, value: float) -> float:
        checked = ensure_finite_float(value)
        assert checked is not None
        return checked

    @field_validator("request_text", mode="before")
    @classmethod
    def validate_request_text(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("request_text must be a string.")
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            return None
        if len(cleaned) < 2 or len(cleaned) > 2000:
            raise ValueError("request_text must be between 2 and 2000 characters.")
        return cleaned

    @field_validator("canonical_category_key", "selected_service_category", mode="before")
    @classmethod
    def normalize_category_strings(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="category", max_length=100)

    @model_validator(mode="after")
    def validate_workflow_and_schedule(self) -> "ServiceRequestCreateRequest":
        key, label = resolve_and_validate_workflow_category(
            self.workflow_type,
            self.canonical_category_key,
            self.selected_service_category,
        )
        self.canonical_category_key = key
        self.selected_service_category = label

        if self.request_text is None and self.canonical_category_key is None:
            raise ValueError(
                "Either request_text or a canonical service category must be provided."
            )
        if self.scheduled_end is not None and self.scheduled_end <= self.scheduled_start:
            raise ValueError("scheduled_end must be after scheduled_start.")
        return self


class ServiceRequestUpdateRequest(BaseModel):
    """Client-mutable pre-booking updates on a service request.

    System-managed fields (``requester_id``, ``workflow_type``,
    ``ml_classification``, ``status``, ``price_range_estimate``,
    ``selected_booking_id``, ``linked_helper_requirement_id``,
    ``is_deleted``, and timestamps) are forbidden.
    """

    model_config = ConfigDict(extra="forbid")

    request_text: str | None = None
    canonical_category_key: str | None = None
    selected_service_category: str | None = None
    task_complexity: TaskComplexity | None = None
    expected_duration_hours: float | None = Field(default=None, gt=0.0, le=72.0)
    number_of_workers: int | None = Field(default=None, ge=1, le=50)
    urgency: UrgencyLevel | None = None
    material_required: bool | None = None
    location: GeoJsonPoint | None = None
    address: ServiceRequestAddress | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None

    @field_validator("expected_duration_hours", "number_of_workers", mode="before")
    @classmethod
    def reject_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("expected_duration_hours")
    @classmethod
    def check_finite_duration(cls, value: float | None) -> float | None:
        return ensure_finite_float(value)

    @field_validator("request_text", mode="before")
    @classmethod
    def validate_request_text(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("request_text must be a string.")
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            return None
        if len(cleaned) < 2 or len(cleaned) > 2000:
            raise ValueError("request_text must be between 2 and 2000 characters.")
        return cleaned

    @field_validator("canonical_category_key", "selected_service_category", mode="before")
    @classmethod
    def normalize_category_strings(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="category", max_length=100)

    @model_validator(mode="after")
    def validate_update_payload(self) -> "ServiceRequestUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one updatable field must be provided.")
        non_nullable = {
            "task_complexity",
            "expected_duration_hours",
            "number_of_workers",
            "urgency",
            "material_required",
            "location",
            "address",
            "scheduled_start",
        }
        for field_name in self.model_fields_set & non_nullable:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be set to null.")

        key, label = resolve_service_request_update_category(
            self.canonical_category_key,
            self.selected_service_category,
        )
        self.canonical_category_key = key
        self.selected_service_category = label

        if (
            self.scheduled_start is not None
            and self.scheduled_end is not None
            and self.scheduled_end <= self.scheduled_start
        ):
            raise ValueError("scheduled_end must be after scheduled_start.")
        return self


class ServiceRequestResponse(BaseModel):
    """Full persisted API/DB representation of a ``service_requests`` document."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    requester_id: PyObjectIdStr
    workflow_type: ServiceRequestWorkflowType
    request_text: str | None = None
    ml_classification: ServiceRequestMLClassification | None = None
    canonical_category_key: str | None = None
    selected_service_category: str | None = None
    task_complexity: TaskComplexity
    expected_duration_hours: float = Field(..., gt=0.0, le=72.0)
    number_of_workers: int = Field(default=1, ge=1, le=50)
    urgency: UrgencyLevel
    material_required: bool
    location: GeoJsonPoint
    address: ServiceRequestAddress
    scheduled_start: datetime
    scheduled_end: datetime
    status: ServiceRequestStatus
    price_range_estimate: ServiceRequestPriceRangeEstimate | None = None
    selected_booking_id: PyObjectIdStr | None = None
    linked_helper_requirement_id: PyObjectIdStr | None = None
    is_deleted: bool = False
    created_at: datetime
    updated_at: datetime

    @field_validator("expected_duration_hours", "number_of_workers", mode="before")
    @classmethod
    def reject_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("expected_duration_hours")
    @classmethod
    def check_finite_duration(cls, value: float) -> float:
        checked = ensure_finite_float(value)
        assert checked is not None
        return checked

    @field_validator("canonical_category_key", "selected_service_category", mode="before")
    @classmethod
    def normalize_category_strings(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="category", max_length=100)

    @model_validator(mode="after")
    def validate_state_and_clarification_gates(self) -> "ServiceRequestResponse":
        if self.scheduled_end <= self.scheduled_start:
            raise ValueError("scheduled_end must be after scheduled_start.")

        key, label = resolve_and_validate_workflow_category(
            self.workflow_type,
            self.canonical_category_key,
            self.selected_service_category,
        )
        self.canonical_category_key = key
        self.selected_service_category = label

        if self.ml_classification is not None:
            if (
                self.ml_classification.needs_clarification
                or self.ml_classification.status in _MODEL1_UNRESOLVED_STATUSES
            ) and self.status in _READY_REQUEST_STATUSES:
                raise ValueError(
                    "Unresolved or clarification-required requests cannot enter open, provider_selected, or booked status."
                )
            if (
                self.ml_classification.predicted_category == "Out-of-Scope"
                or self.ml_classification.status == "out_of_scope"
            ) and self.status not in {"draft", "out_of_scope", "cancelled"}:
                raise ValueError("Out-of-Scope requests cannot proceed to active matching.")
            if (
                self.ml_classification.predicted_category == "Helper"
                and self.canonical_category_key is None
                and self.status in _READY_REQUEST_STATUSES
            ):
                raise ValueError(
                    "Generic 'Helper' classification requires explicit canonical helper sub-skill confirmation before matching."
                )

        if self.status in _READY_REQUEST_STATUSES and self.canonical_category_key is None:
            raise ValueError(
                f"canonical_category_key is required when request status is '{self.status}'."
            )

        if self.selected_booking_id is not None and self.workflow_type != "customer_to_provider":
            raise ValueError("selected_booking_id applies only to customer_to_provider.")
        if self.linked_helper_requirement_id is not None and self.workflow_type != "customer_to_helper":
            raise ValueError(
                "linked_helper_requirement_id applies only to customer_to_helper."
            )
        return self


ServiceRequest = ServiceRequestResponse
