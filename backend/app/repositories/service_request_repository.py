"""Asynchronous repository for ``service_requests`` persistence and status updates."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from typing import Any

from bson import ObjectId
from pymongo import DESCENDING

from ..schemas.service_request import (
    ServiceRequestCreateRequest,
    ServiceRequestMLClassification,
    ServiceRequestPriceRangeEstimate,
    ServiceRequestResponse,
    ServiceRequestStatus,
    ServiceRequestUpdateRequest,
    ServiceRequestWorkflowType,
    resolve_service_request_update_category,
)
from .base import BaseRepository, to_object_id, utc_now


class ServiceRequestRepository(BaseRepository):
    """Async data access repository for the ``service_requests`` collection."""

    def __init__(self, database: Any) -> None:
        super().__init__(database, "service_requests")

    async def create_service_request(
        self,
        requester_id: str | ObjectId,
        payload: ServiceRequestCreateRequest,
        *,
        status: ServiceRequestStatus = "draft",
        ml_classification: ServiceRequestMLClassification | None = None,
        session: Any | None = None,
    ) -> ServiceRequestResponse:
        """Persist a new service request for an authenticated requester."""
        requester_oid = to_object_id(requester_id, field_name="requester_id")
        now = utc_now()
        scheduled_end = (
            payload.scheduled_end
            if payload.scheduled_end is not None
            else payload.scheduled_start + timedelta(hours=payload.expected_duration_hours)
        )
        doc: dict[str, Any] = {
            **payload.model_dump(),
            "requester_id": requester_oid,
            "scheduled_end": scheduled_end,
            "ml_classification": (
                ml_classification.model_dump() if ml_classification is not None else None
            ),
            "status": status,
            "price_range_estimate": None,
            "selected_booking_id": None,
            "linked_helper_requirement_id": None,
            "is_deleted": False,
            "created_at": now,
            "updated_at": now,
        }
        # Validate domain and clarification gates prior to persistence
        preview_doc = {**doc, "_id": ObjectId()}
        ServiceRequestResponse.model_validate(preview_doc)

        inserted_id = await self._insert_one(doc, session=session)
        doc["_id"] = inserted_id
        return ServiceRequestResponse.model_validate(doc)

    async def find_by_id(
        self,
        request_id: str | ObjectId,
        *,
        include_deleted: bool = False,
        session: Any | None = None,
    ) -> ServiceRequestResponse | None:
        """Fetch a service request document by ObjectId."""
        oid = to_object_id(request_id, field_name="request_id")
        query: dict[str, Any] = {"_id": oid}
        if not include_deleted:
            query["is_deleted"] = False
        doc = await self._find_one(query, session=session)
        return ServiceRequestResponse.model_validate(doc) if doc is not None else None

    async def list_by_requester(
        self,
        requester_id: str | ObjectId,
        *,
        status: ServiceRequestStatus | None = None,
        workflow_type: ServiceRequestWorkflowType | None = None,
        include_deleted: bool = False,
        limit: int = 50,
        skip: int = 0,
        session: Any | None = None,
    ) -> list[ServiceRequestResponse]:
        """List service requests for a requester sorted newest-first."""
        requester_oid = to_object_id(requester_id, field_name="requester_id")
        query: dict[str, Any] = {"requester_id": requester_oid}
        if status is not None:
            query["status"] = status
        if workflow_type is not None:
            query["workflow_type"] = workflow_type
        if not include_deleted:
            query["is_deleted"] = False

        docs = await self._find_many(
            query,
            sort=[("created_at", DESCENDING)],
            skip=skip,
            limit=limit,
            session=session,
        )
        return [ServiceRequestResponse.model_validate(doc) for doc in docs]

    async def update_fields(
        self,
        request_id: str | ObjectId,
        update: ServiceRequestUpdateRequest,
        *,
        allowed_statuses: Sequence[ServiceRequestStatus] | None = None,
        session: Any | None = None,
    ) -> ServiceRequestResponse | None:
        """Update permitted client-mutable fields, optionally gated on current status."""
        oid = to_object_id(request_id, field_name="request_id")
        updates = update.model_dump(exclude_unset=True)
        # Keep synced canonical key + display label paired if either was supplied
        if (
            "canonical_category_key" in updates
            or "selected_service_category" in updates
        ):
            updates["canonical_category_key"] = update.canonical_category_key
            updates["selected_service_category"] = update.selected_service_category
        updates["updated_at"] = utc_now()

        query: dict[str, Any] = {"_id": oid, "is_deleted": False}
        if allowed_statuses is not None:
            if not allowed_statuses:
                raise ValueError("allowed_statuses cannot be empty when specified.")
            query["status"] = {"$in": list(allowed_statuses)}

        doc = await self._find_one_and_update(query, {"$set": updates}, session=session)
        return ServiceRequestResponse.model_validate(doc) if doc is not None else None

    async def update_status(
        self,
        request_id: str | ObjectId,
        *,
        expected_statuses: Sequence[ServiceRequestStatus],
        new_status: ServiceRequestStatus,
        ml_classification: ServiceRequestMLClassification | None = None,
        canonical_category_key: str | None = None,
        selected_service_category: str | None = None,
        price_range_estimate: ServiceRequestPriceRangeEstimate | None = None,
        selected_booking_id: str | ObjectId | None = None,
        clear_selected_booking: bool = False,
        linked_helper_requirement_id: str | ObjectId | None = None,
        session: Any | None = None,
    ) -> ServiceRequestResponse | None:
        """Atomically transition request status using a conditional expected-status filter."""
        if not expected_statuses:
            raise ValueError("expected_statuses must contain at least one status.")
        oid = to_object_id(request_id, field_name="request_id")

        set_fields: dict[str, Any] = {
            "status": new_status,
            "updated_at": utc_now(),
        }
        if ml_classification is not None:
            set_fields["ml_classification"] = ml_classification.model_dump()
        if canonical_category_key is not None or selected_service_category is not None:
            synced_key, synced_label = resolve_service_request_update_category(
                canonical_category_key,
                selected_service_category,
            )
            set_fields["canonical_category_key"] = synced_key
            set_fields["selected_service_category"] = synced_label
        if price_range_estimate is not None:
            set_fields["price_range_estimate"] = price_range_estimate.model_dump()
        if clear_selected_booking:
            set_fields["selected_booking_id"] = None
        elif selected_booking_id is not None:
            set_fields["selected_booking_id"] = to_object_id(
                selected_booking_id, field_name="selected_booking_id"
            )
        if linked_helper_requirement_id is not None:
            set_fields["linked_helper_requirement_id"] = to_object_id(
                linked_helper_requirement_id, field_name="linked_helper_requirement_id"
            )

        query: dict[str, Any] = {
            "_id": oid,
            "is_deleted": False,
            "status": {"$in": list(expected_statuses)},
        }
        doc = await self._find_one_and_update(query, {"$set": set_fields}, session=session)
        return ServiceRequestResponse.model_validate(doc) if doc is not None else None

    async def count_matching(
        self,
        *,
        status: ServiceRequestStatus | None = None,
        session: Any | None = None,
    ) -> int:
        """Count non-deleted service requests filtered optionally by status."""
        query: dict[str, Any] = {"is_deleted": False}
        if status is not None:
            query["status"] = status
        return await self._count_documents(query, session=session)
