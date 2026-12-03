"""Asynchronous repository for ``helper_requirements`` persistence and geo discovery."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from bson import ObjectId
from pydantic import AliasChoices, BaseModel, ConfigDict, Field
from pymongo import DESCENDING

from ..schemas.booking import RequesterRole
from ..schemas.helper_requirement import (
    HelperRequirementCreateRequest,
    HelperRequirementResponse,
    HelperRequirementStatus,
)
from ..schemas.service_request import (
    ServiceRequestPriceRangeEstimate,
    TaskComplexity,
    UrgencyLevel,
)
from ..schemas.user import PyObjectIdStr
from ..schemas.worker_common import GeoJsonPoint, HelperWorkflowType, LocationZone
from .base import BaseRepository, to_object_id, utc_now


class NearbyHelperRequirementItem(BaseModel):
    """Privacy-preserving open helper requirement shown to helpers before acceptance.

    Excludes street-level address details and exact coordinates pre-acceptance.
    """

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    workflow_type: HelperWorkflowType
    requester_id: PyObjectIdStr
    requester_role: RequesterRole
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
    city: str
    locality: str | None = None
    location_zone: LocationZone
    status: HelperRequirementStatus
    distance_km: float = Field(..., ge=0.0, le=100.0)


class HelperRequirementRepository(BaseRepository):
    """Async data access repository for the ``helper_requirements`` collection."""

    def __init__(self, database: Any) -> None:
        super().__init__(database, "helper_requirements")

    async def create_requirement(
        self,
        requester_id: str | ObjectId,
        requester_role: RequesterRole,
        payload: HelperRequirementCreateRequest,
        *,
        price_range_estimate: ServiceRequestPriceRangeEstimate | None = None,
        session: Any | None = None,
    ) -> HelperRequirementResponse:
        """Create a new C2H or P2H helper requirement document."""
        requester_oid = to_object_id(requester_id, field_name="requester_id")
        now = utc_now()
        doc: dict[str, Any] = {
            "workflow_type": payload.workflow_type,
            "requester_id": requester_oid,
            "requester_role": requester_role,
            "source_service_request_id": (
                to_object_id(
                    payload.source_service_request_id,
                    field_name="source_service_request_id",
                )
                if payload.source_service_request_id is not None
                else None
            ),
            "parent_booking_id": (
                to_object_id(payload.parent_booking_id, field_name="parent_booking_id")
                if payload.parent_booking_id is not None
                else None
            ),
            "title": payload.title,
            "description": payload.description,
            "required_skill_key": payload.required_skill_key,
            "required_skill_label": payload.required_skill_label,
            "additional_skill_keys": list(payload.additional_skill_keys),
            "number_of_workers": int(payload.number_of_workers),
            "filled_workers_count": 0,
            "task_complexity": payload.task_complexity,
            "expected_duration_hours": float(payload.expected_duration_hours),
            "urgency": payload.urgency,
            "material_required": bool(payload.material_required),
            "location": payload.location.model_dump(),
            "address": payload.address.model_dump(),
            "scheduled_start": payload.scheduled_start,
            "scheduled_end": payload.scheduled_end,
            "application_deadline": payload.application_deadline,
            "status": "open",
            "price_range_estimate": (
                price_range_estimate.model_dump() if price_range_estimate is not None else None
            ),
            "is_deleted": False,
            "created_at": now,
            "updated_at": now,
        }
        inserted_id = await self._insert_one(doc, session=session)
        doc["_id"] = inserted_id
        return HelperRequirementResponse.model_validate(doc)

    async def find_by_id(
        self,
        requirement_id: str | ObjectId,
        *,
        include_deleted: bool = False,
        session: Any | None = None,
    ) -> HelperRequirementResponse | None:
        """Fetch a single helper requirement by ``_id``."""
        oid = to_object_id(requirement_id, field_name="requirement_id")
        query: dict[str, Any] = {"_id": oid}
        if not include_deleted:
            query["is_deleted"] = False
        doc = await self._find_one(query, session=session)
        return HelperRequirementResponse.model_validate(doc) if doc is not None else None

    async def list_by_requester(
        self,
        requester_id: str | ObjectId,
        *,
        status: HelperRequirementStatus | None = None,
        limit: int = 50,
        session: Any | None = None,
    ) -> list[HelperRequirementResponse]:
        """List helper requirements posted by a customer or provider."""
        requester_oid = to_object_id(requester_id, field_name="requester_id")
        query: dict[str, Any] = {"requester_id": requester_oid, "is_deleted": False}
        if status is not None:
            query["status"] = status
        docs = await self._find_many(
            query,
            sort=[("created_at", DESCENDING)],
            limit=limit,
            session=session,
        )
        return [HelperRequirementResponse.model_validate(doc) for doc in docs]

    async def find_nearby_open_requirements(
        self,
        *,
        longitude: float,
        latitude: float,
        max_distance_km: float = 25.0,
        skill_keys: Sequence[str] | None = None,
        workflow_types: Sequence[HelperWorkflowType] | None = None,
        limit: int = 50,
        session: Any | None = None,
    ) -> list[NearbyHelperRequirementItem]:
        """Discover nearby open helper postings without exposing street addresses."""
        point = GeoJsonPoint(coordinates=(longitude, latitude))
        geo_query: dict[str, Any] = {
            "is_deleted": False,
            "status": {"$in": ["open", "partially_filled"]},
            "$expr": {"$lt": ["$filled_workers_count", "$number_of_workers"]},
        }
        if skill_keys:
            geo_query["required_skill_key"] = {"$in": list(skill_keys)}
        if workflow_types:
            geo_query["workflow_type"] = {"$in": list(workflow_types)}

        pipeline: list[dict[str, Any]] = [
            {
                "$geoNear": {
                    "near": {"type": "Point", "coordinates": list(point.coordinates)},
                    "distanceField": "distance_meters",
                    "maxDistance": max_distance_km * 1000.0,
                    "spherical": True,
                    "query": geo_query,
                }
            },
            {
                "$addFields": {
                    "distance_km": {"$divide": ["$distance_meters", 1000.0]},
                    "city": "$address.city",
                    "locality": "$address.locality",
                    "location_zone": "$address.location_zone",
                }
            },
            {"$project": {"location": 0, "address": 0}},
            {"$limit": limit},
        ]
        docs = await self._aggregate(pipeline, limit=limit, session=session)
        return [NearbyHelperRequirementItem.model_validate(doc) for doc in docs]

    async def increment_filled_workers_conditionally(
        self,
        requirement_id: str | ObjectId,
        *,
        session: Any | None = None,
    ) -> HelperRequirementResponse | None:
        """Atomically fill one slot on an open/partially_filled requirement."""
        oid = to_object_id(requirement_id, field_name="requirement_id")
        now = utc_now()
        doc = await self._find_one_and_update(
            {
                "_id": oid,
                "is_deleted": False,
                "status": {"$in": ["open", "partially_filled"]},
                "$expr": {"$lt": ["$filled_workers_count", "$number_of_workers"]},
            },
            {"$inc": {"filled_workers_count": 1}, "$set": {"updated_at": now}},
            session=session,
        )
        if doc is None:
            return None

        target_status: HelperRequirementStatus = (
            "filled" if doc["filled_workers_count"] >= doc["number_of_workers"] else "partially_filled"
        )
        if doc.get("status") != target_status:
            updated = await self._find_one_and_update(
                {"_id": oid, "is_deleted": False},
                {"$set": {"status": target_status, "updated_at": utc_now()}},
                session=session,
            )
            if updated is not None:
                doc = updated
        return HelperRequirementResponse.model_validate(doc)

    async def count_matching(
        self,
        *,
        status: HelperRequirementStatus | None = None,
        workflow_type: HelperWorkflowType | None = None,
        session: Any | None = None,
    ) -> int:
        """Count non-deleted helper requirements matching optional filters."""
        query: dict[str, Any] = {"is_deleted": False}
        if status is not None:
            query["status"] = status
        if workflow_type is not None:
            query["workflow_type"] = workflow_type
        return await self._count_documents(query, session=session)
