"""Pydantic v2 request and response schemas for ``bookings``."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from .service_request import WorkflowType, resolve_and_validate_workflow_category
from .user import PyObjectIdStr
from .worker_common import (
    GeoJsonPoint,
    LocationZone,
    ensure_finite_float,
    normalize_optional_text,
    normalize_required_text,
    reject_bool_numeric,
)

BookingWorkflowType = WorkflowType
RequesterRole = Literal["customer", "provider"]
WorkerRole = Literal["provider", "helper"]
BookingStatus = Literal[
    "pending_acceptance",
    "accepted",
    "in_progress",
    "completed",
    "rejected",
    "cancelled_by_requester",
    "cancelled_by_worker",
    "expired",
]
BookingTransitionTargetStatus = Literal[
    "accepted",
    "in_progress",
    "completed",
    "rejected",
    "cancelled_by_requester",
    "cancelled_by_worker",
    "expired",
]

_IDEMPOTENCY_KEY_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_PRE_ACCEPTANCE_LOCKED_STATUSES: frozenset[str] = frozenset(
    {"pending_acceptance", "rejected", "expired"}
)


def _validate_optional_idempotency_key(value: object) -> str | None:
    """Validate optional retry idempotency key without collapsing empty strings silently."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("idempotency_key must be a string.")
    if value != value.strip() or not _IDEMPOTENCY_KEY_PATTERN.fullmatch(value):
        raise ValueError(
            "idempotency_key must be 1..128 characters using only [A-Za-z0-9._:-] with no whitespace."
        )
    return value


class BookingServiceLocation(BaseModel):
    """Geo-bounded location snapshot on ``bookings`` (address masked before acceptance)."""

    model_config = ConfigDict(extra="forbid")

    location: GeoJsonPoint
    city: str
    locality: str | None = None
    location_zone: LocationZone
    address_unlocked: bool = False

    @field_validator("city", mode="before")
    @classmethod
    def validate_city(cls, value: object) -> str:
        return normalize_required_text(value, field_name="city", min_length=1, max_length=100)

    @field_validator("locality", mode="before")
    @classmethod
    def validate_locality(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="locality", max_length=100)


class BookingStatusHistoryEntry(BaseModel):
    """Single immutable booking lifecycle audit entry."""

    model_config = ConfigDict(extra="forbid")

    status: BookingStatus
    changed_by: PyObjectIdStr
    reason: str | None = None
    changed_at: datetime

    @field_validator("reason", mode="before")
    @classmethod
    def validate_reason(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="reason", max_length=500)


class BookingPriceEstimateSnapshot(BaseModel):
    """Stage 2 Model 4 preliminary INR price estimate snapshot."""

    model_config = ConfigDict(extra="forbid")

    estimated_price_inr: float = Field(..., ge=0.0)
    currency: Literal["INR"] = "INR"
    distance_km: float = Field(..., ge=0.0, le=100.0)
    model_version: str
    data_provenance: Literal["synthetic_training_data"] = "synthetic_training_data"
    is_preliminary_estimate: bool = True
    estimated_at: datetime

    @field_validator("estimated_price_inr", "distance_km", mode="before")
    @classmethod
    def reject_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("estimated_price_inr", "distance_km")
    @classmethod
    def check_finite_floats(cls, value: float) -> float:
        checked = ensure_finite_float(value)
        assert checked is not None
        return checked

    @field_validator("model_version", mode="before")
    @classmethod
    def validate_model_version(cls, value: object) -> str:
        return normalize_required_text(
            value, field_name="model_version", min_length=1, max_length=50
        )


def _validate_booking_workflow_references(
    *,
    workflow_type: BookingWorkflowType,
    service_request_id: str | None,
    helper_requirement_id: str | None,
    helper_application_id: str | None,
    parent_booking_id: str | None,
    canonical_category_key: str,
) -> None:
    """Enforce structural workflow-scoped references and category compatibility."""
    resolve_and_validate_workflow_category(workflow_type, canonical_category_key, None)

    if workflow_type == "customer_to_provider":
        if service_request_id is None:
            raise ValueError("service_request_id is required for customer_to_provider bookings.")
        if helper_requirement_id is not None or helper_application_id is not None:
            raise ValueError(
                "helper_requirement_id and helper_application_id are not valid for customer_to_provider."
            )
        if parent_booking_id is not None:
            raise ValueError("parent_booking_id applies only to provider_to_helper.")
        return

    if helper_requirement_id is None:
        raise ValueError(f"helper_requirement_id is required for {workflow_type} bookings.")

    if workflow_type == "customer_to_helper":
        if parent_booking_id is not None:
            raise ValueError("parent_booking_id applies only to provider_to_helper.")
    elif service_request_id is not None:
        raise ValueError("service_request_id cannot be set on provider_to_helper bookings.")


class BookingCreateRequest(BaseModel):
    """Client payload to initiate an atomic 1-worker booking across any workflow.

    System-managed lifecycle fields (``booking_code``, ``requester_id``,
    ``requester_role``, ``worker_role``, ``status``, ``status_history``,
    ``service_location``, timestamps, ``price_estimate_snapshot``,
    ``agreed_price_inr``, and ``reviewed_by_requester``) are forbidden.
    """

    model_config = ConfigDict(extra="forbid")

    workflow_type: BookingWorkflowType
    service_request_id: PyObjectIdStr | None = None
    helper_requirement_id: PyObjectIdStr | None = None
    helper_application_id: PyObjectIdStr | None = None
    parent_booking_id: PyObjectIdStr | None = None
    worker_id: PyObjectIdStr
    worker_profile_id: PyObjectIdStr
    canonical_category_key: str
    scheduled_start: datetime
    scheduled_end: datetime
    expected_duration_hours: float = Field(..., gt=0.0, le=72.0)
    idempotency_key: str | None = None

    @field_validator("expected_duration_hours", mode="before")
    @classmethod
    def reject_bool_duration(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("expected_duration_hours")
    @classmethod
    def check_finite_duration(cls, value: float) -> float:
        checked = ensure_finite_float(value)
        assert checked is not None
        return checked

    @field_validator("canonical_category_key", mode="before")
    @classmethod
    def validate_category_key(cls, value: object) -> str:
        return normalize_required_text(
            value, field_name="canonical_category_key", min_length=2, max_length=100
        )

    @field_validator("idempotency_key", mode="before")
    @classmethod
    def validate_idempotency_key(cls, value: object) -> str | None:
        return _validate_optional_idempotency_key(value)

    @model_validator(mode="after")
    def validate_booking_request(self) -> "BookingCreateRequest":
        if self.scheduled_end <= self.scheduled_start:
            raise ValueError("scheduled_end must be after scheduled_start.")
        _validate_booking_workflow_references(
            workflow_type=self.workflow_type,
            service_request_id=self.service_request_id,
            helper_requirement_id=self.helper_requirement_id,
            helper_application_id=self.helper_application_id,
            parent_booking_id=self.parent_booking_id,
            canonical_category_key=self.canonical_category_key,
        )
        return self


class BookingStatusUpdateRequest(BaseModel):
    """Client/actor payload for valid post-creation booking lifecycle transitions."""

    model_config = ConfigDict(extra="forbid")

    status: BookingTransitionTargetStatus
    reason: str | None = None

    @field_validator("reason", mode="before")
    @classmethod
    def validate_reason(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="reason", max_length=500)


class BookingResponse(BaseModel):
    """Full persisted API/DB representation of a ``bookings`` document."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    booking_code: str
    workflow_type: BookingWorkflowType
    service_request_id: PyObjectIdStr | None = None
    helper_requirement_id: PyObjectIdStr | None = None
    helper_application_id: PyObjectIdStr | None = None
    parent_booking_id: PyObjectIdStr | None = None
    requester_id: PyObjectIdStr
    requester_role: RequesterRole
    worker_id: PyObjectIdStr
    worker_role: WorkerRole
    worker_profile_id: PyObjectIdStr
    canonical_category_key: str
    scheduled_start: datetime
    scheduled_end: datetime
    expected_duration_hours: float = Field(..., gt=0.0, le=72.0)
    service_location: BookingServiceLocation
    status: BookingStatus
    status_history: list[BookingStatusHistoryEntry] = Field(..., min_length=1)
    requested_at: datetime
    responded_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    cancellation_reason: str | None = None
    price_estimate_snapshot: BookingPriceEstimateSnapshot | None = None
    agreed_price_inr: float | None = Field(default=None, ge=0.0)
    reviewed_by_requester: bool = False
    idempotency_key: str | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("expected_duration_hours", "agreed_price_inr", mode="before")
    @classmethod
    def reject_bool_numbers(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("expected_duration_hours", "agreed_price_inr")
    @classmethod
    def check_finite_floats(cls, value: float | None) -> float | None:
        return ensure_finite_float(value)

    @field_validator("booking_code", mode="before")
    @classmethod
    def validate_booking_code(cls, value: object) -> str:
        return normalize_required_text(value, field_name="booking_code", min_length=3, max_length=64)

    @field_validator("canonical_category_key", mode="before")
    @classmethod
    def validate_category_key(cls, value: object) -> str:
        return normalize_required_text(
            value, field_name="canonical_category_key", min_length=2, max_length=100
        )

    @field_validator("cancellation_reason", mode="before")
    @classmethod
    def validate_cancellation_reason(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="cancellation_reason", max_length=500)

    @field_validator("idempotency_key", mode="before")
    @classmethod
    def validate_idempotency_key(cls, value: object) -> str | None:
        return _validate_optional_idempotency_key(value)

    @model_validator(mode="after")
    def validate_booking_document(self) -> "BookingResponse":
        if self.requester_id == self.worker_id:
            raise ValueError("requester_id and worker_id must belong to different users.")
        if self.scheduled_end <= self.scheduled_start:
            raise ValueError("scheduled_end must be after scheduled_start.")

        _validate_booking_workflow_references(
            workflow_type=self.workflow_type,
            service_request_id=self.service_request_id,
            helper_requirement_id=self.helper_requirement_id,
            helper_application_id=self.helper_application_id,
            parent_booking_id=self.parent_booking_id,
            canonical_category_key=self.canonical_category_key,
        )

        if self.service_location.address_unlocked and self.status in _PRE_ACCEPTANCE_LOCKED_STATUSES:
            raise ValueError(
                "address_unlocked cannot be true before booking acceptance."
            )
        if self.status == "completed" and self.completed_at is None:
            raise ValueError("completed_at is required when booking status is 'completed'.")
        if (
            self.status in {"cancelled_by_requester", "cancelled_by_worker"}
            and self.cancelled_at is None
        ):
            raise ValueError("cancelled_at is required when booking is cancelled.")
        if self.reviewed_by_requester and self.status != "completed":
            raise ValueError("reviewed_by_requester can only be true for completed bookings.")
        return self


Booking = BookingResponse
