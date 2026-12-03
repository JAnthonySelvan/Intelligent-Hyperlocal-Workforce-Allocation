"""Asynchronous repository for ``bookings`` persistence and conditional transitions."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pymongo import ASCENDING, DESCENDING

from ..schemas.booking import (
    BookingCreateRequest,
    BookingPriceEstimateSnapshot,
    BookingResponse,
    BookingServiceLocation,
    BookingStatus,
    BookingWorkflowType,
    RequesterRole,
    WorkerRole,
)
from ..schemas.user import PyObjectIdStr
from ..schemas.worker_common import (
    ensure_finite_float,
    normalize_optional_text,
    normalize_required_text,
    reject_bool_numeric,
)
from .base import BaseRepository, to_object_id, utc_now


class BookingCreateRecord(BaseModel):
    """Typed persistence payload for creating a ``bookings`` document."""

    model_config = ConfigDict(extra="forbid")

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
    status: BookingStatus = "pending_acceptance"
    changed_by: PyObjectIdStr
    initial_reason: str | None = None
    responded_at: datetime | None = None
    price_estimate_snapshot: BookingPriceEstimateSnapshot | None = None
    agreed_price_inr: float | None = Field(default=None, ge=0.0)
    idempotency_key: str | None = None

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

    @field_validator("initial_reason", mode="before")
    @classmethod
    def validate_reason(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="initial_reason", max_length=500)

    @field_validator("idempotency_key", mode="before")
    @classmethod
    def validate_idempotency_key(cls, value: object) -> str | None:
        return BookingResponse.validate_idempotency_key(value)

    @model_validator(mode="after")
    def validate_record(self) -> BookingCreateRecord:
        if self.requester_id == self.worker_id:
            raise ValueError("requester_id and worker_id must belong to different users.")
        if self.scheduled_end <= self.scheduled_start:
            raise ValueError("scheduled_end must be after scheduled_start.")
        BookingCreateRequest(
            workflow_type=self.workflow_type,
            service_request_id=self.service_request_id,
            helper_requirement_id=self.helper_requirement_id,
            helper_application_id=self.helper_application_id,
            parent_booking_id=self.parent_booking_id,
            worker_id=self.worker_id,
            worker_profile_id=self.worker_profile_id,
            canonical_category_key=self.canonical_category_key,
            scheduled_start=self.scheduled_start,
            scheduled_end=self.scheduled_end,
            expected_duration_hours=self.expected_duration_hours,
            idempotency_key=self.idempotency_key,
        )
        return self


def _optional_oid(value: str | ObjectId | None, *, field_name: str) -> ObjectId | None:
    if value is None:
        return None
    return to_object_id(value, field_name=field_name)


class BookingRepository(BaseRepository):
    """Async data access repository for the ``bookings`` collection."""

    def __init__(self, database: Any) -> None:
        super().__init__(database, "bookings")

    async def create_booking(
        self,
        payload: BookingCreateRecord,
        *,
        session: Any | None = None,
    ) -> BookingResponse:
        """Insert a booking document and raise ``DuplicateKeyRepositoryError`` on conflicts."""
        now = utc_now()
        doc: dict[str, Any] = {
            "booking_code": payload.booking_code,
            "workflow_type": payload.workflow_type,
            "service_request_id": _optional_oid(
                payload.service_request_id, field_name="service_request_id"
            ),
            "helper_requirement_id": _optional_oid(
                payload.helper_requirement_id, field_name="helper_requirement_id"
            ),
            "helper_application_id": _optional_oid(
                payload.helper_application_id, field_name="helper_application_id"
            ),
            "parent_booking_id": _optional_oid(
                payload.parent_booking_id, field_name="parent_booking_id"
            ),
            "requester_id": to_object_id(payload.requester_id, field_name="requester_id"),
            "requester_role": payload.requester_role,
            "worker_id": to_object_id(payload.worker_id, field_name="worker_id"),
            "worker_role": payload.worker_role,
            "worker_profile_id": to_object_id(
                payload.worker_profile_id, field_name="worker_profile_id"
            ),
            "canonical_category_key": payload.canonical_category_key,
            "scheduled_start": payload.scheduled_start,
            "scheduled_end": payload.scheduled_end,
            "expected_duration_hours": payload.expected_duration_hours,
            "service_location": payload.service_location.model_dump(),
            "status": payload.status,
            "status_history": [
                {
                    "status": payload.status,
                    "changed_by": to_object_id(payload.changed_by, field_name="changed_by"),
                    "reason": payload.initial_reason,
                    "changed_at": now,
                }
            ],
            "requested_at": now,
            "responded_at": payload.responded_at,
            "started_at": None,
            "completed_at": None,
            "cancelled_at": None,
            "cancellation_reason": None,
            "price_estimate_snapshot": (
                payload.price_estimate_snapshot.model_dump()
                if payload.price_estimate_snapshot is not None
                else None
            ),
            "agreed_price_inr": payload.agreed_price_inr,
            "reviewed_by_requester": False,
            "idempotency_key": payload.idempotency_key,
            "created_at": now,
            "updated_at": now,
        }
        BookingResponse.model_validate({**doc, "_id": ObjectId()})

        inserted_id = await self._insert_one(doc, session=session)
        doc["_id"] = inserted_id
        return BookingResponse.model_validate(doc)

    async def find_by_id(
        self,
        booking_id: str | ObjectId,
        *,
        session: Any | None = None,
    ) -> BookingResponse | None:
        """Fetch a booking document by ObjectId."""
        oid = to_object_id(booking_id, field_name="booking_id")
        doc = await self._find_one({"_id": oid}, session=session)
        return BookingResponse.model_validate(doc) if doc is not None else None

    async def find_by_booking_code(
        self,
        booking_code: str,
        *,
        session: Any | None = None,
    ) -> BookingResponse | None:
        """Fetch a booking document by its unique human-readable ``booking_code``."""
        cleaned_code = normalize_required_text(
            booking_code, field_name="booking_code", min_length=3, max_length=64
        )
        doc = await self._find_one({"booking_code": cleaned_code}, session=session)
        return BookingResponse.model_validate(doc) if doc is not None else None

    async def find_by_idempotency_key(
        self,
        requester_id: str | ObjectId,
        idempotency_key: str,
        *,
        session: Any | None = None,
    ) -> BookingResponse | None:
        """Fetch an existing booking using ``(requester_id, idempotency_key)``."""
        requester_oid = to_object_id(requester_id, field_name="requester_id")
        cleaned_key = BookingResponse.validate_idempotency_key(idempotency_key)
        if cleaned_key is None:
            raise ValueError("idempotency_key cannot be None.")
        doc = await self._find_one(
            {"requester_id": requester_oid, "idempotency_key": cleaned_key},
            session=session,
        )
        return BookingResponse.model_validate(doc) if doc is not None else None

    async def list_by_requester(
        self,
        requester_id: str | ObjectId,
        *,
        status: BookingStatus | None = None,
        limit: int = 50,
        skip: int = 0,
        session: Any | None = None,
    ) -> list[BookingResponse]:
        """List bookings for a requester sorted newest-first."""
        requester_oid = to_object_id(requester_id, field_name="requester_id")
        query: dict[str, Any] = {"requester_id": requester_oid}
        if status is not None:
            query["status"] = status
        docs = await self._find_many(
            query,
            sort=[("created_at", DESCENDING)],
            skip=skip,
            limit=limit,
            session=session,
        )
        return [BookingResponse.model_validate(doc) for doc in docs]

    async def list_by_worker(
        self,
        worker_id: str | ObjectId,
        *,
        status: BookingStatus | None = None,
        limit: int = 50,
        skip: int = 0,
        session: Any | None = None,
    ) -> list[BookingResponse]:
        """List bookings assigned to a worker ordered by ``scheduled_start`` ascending."""
        worker_oid = to_object_id(worker_id, field_name="worker_id")
        query: dict[str, Any] = {"worker_id": worker_oid}
        if status is not None:
            query["status"] = status
        docs = await self._find_many(
            query,
            sort=[("scheduled_start", ASCENDING)],
            skip=skip,
            limit=limit,
            session=session,
        )
        return [BookingResponse.model_validate(doc) for doc in docs]

    async def has_overlapping_active_booking(
        self,
        worker_id: str | ObjectId,
        *,
        scheduled_start: datetime,
        scheduled_end: datetime,
        active_statuses: Sequence[BookingStatus] = ("accepted", "in_progress"),
        exclude_booking_id: str | ObjectId | None = None,
        session: Any | None = None,
    ) -> bool:
        """Check whether a worker already has an overlapping booking in ``[start, end)``."""
        if scheduled_end <= scheduled_start:
            raise ValueError("scheduled_end must be after scheduled_start.")
        if not active_statuses:
            raise ValueError("active_statuses cannot be empty.")

        worker_oid = to_object_id(worker_id, field_name="worker_id")
        query: dict[str, Any] = {
            "worker_id": worker_oid,
            "status": {"$in": list(active_statuses)},
            "scheduled_start": {"$lt": scheduled_end},
            "scheduled_end": {"$gt": scheduled_start},
        }
        if exclude_booking_id is not None:
            query["_id"] = {"$ne": to_object_id(exclude_booking_id, field_name="exclude_booking_id")}

        doc = await self._find_one(query, projection={"_id": 1}, session=session)
        return doc is not None

    async def find_active_for_service_request(
        self,
        service_request_id: str | ObjectId,
        *,
        active_statuses: Sequence[BookingStatus] = (
            "pending_acceptance",
            "accepted",
            "in_progress",
            "completed",
        ),
        session: Any | None = None,
    ) -> BookingResponse | None:
        """Fetch an active or completed booking already linked to ``service_request_id``."""
        req_oid = to_object_id(service_request_id, field_name="service_request_id")
        doc = await self._find_one(
            {
                "service_request_id": req_oid,
                "status": {"$in": list(active_statuses)},
            },
            session=session,
        )
        return BookingResponse.model_validate(doc) if doc is not None else None

    async def update_status_conditionally(
        self,
        booking_id: str | ObjectId,
        *,
        expected_statuses: Sequence[BookingStatus],
        new_status: BookingStatus,
        changed_by: str | ObjectId,
        reason: str | None = None,
        requester_id: str | ObjectId | None = None,
        worker_id: str | ObjectId | None = None,
        responded_at: datetime | None = None,
        started_at: datetime | None = None,
        completed_at: datetime | None = None,
        cancelled_at: datetime | None = None,
        cancellation_reason: str | None = None,
        address_unlocked: bool | None = None,
        agreed_price_inr: float | None = None,
        reviewed_by_requester: bool | None = None,
        session: Any | None = None,
    ) -> BookingResponse | None:
        """Atomically transition booking status only when current status matches ``expected_statuses``."""
        if not expected_statuses:
            raise ValueError("expected_statuses must contain at least one status.")

        booking_oid = to_object_id(booking_id, field_name="booking_id")
        actor_oid = to_object_id(changed_by, field_name="changed_by")
        now = utc_now()

        query: dict[str, Any] = {
            "_id": booking_oid,
            "status": {"$in": list(expected_statuses)},
        }
        if requester_id is not None:
            query["requester_id"] = to_object_id(requester_id, field_name="requester_id")
        if worker_id is not None:
            query["worker_id"] = to_object_id(worker_id, field_name="worker_id")

        cleaned_reason = normalize_optional_text(reason, field_name="reason", max_length=500)
        cleaned_cancel_reason = normalize_optional_text(
            cancellation_reason, field_name="cancellation_reason", max_length=500
        )

        set_fields: dict[str, Any] = {
            "status": new_status,
            "updated_at": now,
        }
        if responded_at is not None:
            set_fields["responded_at"] = responded_at
        if started_at is not None:
            set_fields["started_at"] = started_at
        if completed_at is not None:
            set_fields["completed_at"] = completed_at
        if cancelled_at is not None:
            set_fields["cancelled_at"] = cancelled_at
        if cleaned_cancel_reason is not None:
            set_fields["cancellation_reason"] = cleaned_cancel_reason
        if address_unlocked is not None:
            set_fields["service_location.address_unlocked"] = address_unlocked
        if agreed_price_inr is not None:
            reject_bool_numeric(agreed_price_inr)
            checked_price = ensure_finite_float(agreed_price_inr)
            if checked_price is None or checked_price < 0.0:
                raise ValueError("agreed_price_inr must be a non-negative finite number.")
            set_fields["agreed_price_inr"] = checked_price
        if reviewed_by_requester is not None:
            set_fields["reviewed_by_requester"] = reviewed_by_requester

        update_doc: dict[str, Any] = {
            "$set": set_fields,
            "$push": {
                "status_history": {
                    "status": new_status,
                    "changed_by": actor_oid,
                    "reason": cleaned_reason,
                    "changed_at": now,
                }
            },
        }
        doc = await self._find_one_and_update(query, update_doc, session=session)
        return BookingResponse.model_validate(doc) if doc is not None else None

    async def count_matching(
        self,
        *,
        status: BookingStatus | None = None,
        workflow_type: BookingWorkflowType | None = None,
        session: Any | None = None,
    ) -> int:
        """Count bookings matching optional status and workflow filters."""
        query: dict[str, Any] = {}
        if status is not None:
            query["status"] = status
        if workflow_type is not None:
            query["workflow_type"] = workflow_type
        return await self._count_documents(query, session=session)
