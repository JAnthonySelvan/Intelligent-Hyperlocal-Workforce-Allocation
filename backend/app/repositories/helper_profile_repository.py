"""Asynchronous repository for ``helper_profiles`` persistence and geo discovery."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from pydantic import AliasChoices, BaseModel, ConfigDict, Field
from pymongo import DESCENDING

from ..schemas.helper_profile import (
    HelperProfileCreateRequest,
    HelperProfileResponse,
    HelperProfileUpdateRequest,
)
from ..schemas.user import PyObjectIdStr
from ..schemas.worker_common import (
    GeoJsonPoint,
    HelperSkillKey,
    HelperSkillLabel,
    HelperWorkflowType,
    LocationZone,
    VerificationStatus,
)
from .base import BaseRepository, to_object_id, utc_now


class NearbyHelperCandidate(BaseModel):
    """Privacy-safe helper projection returned by geo discovery queries."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    user_id: PyObjectIdStr
    skills: list[HelperSkillLabel]
    skill_keys: list[HelperSkillKey]
    preferred_workflows: list[HelperWorkflowType]
    experience_years: float = Field(..., ge=0.0, le=50.0)
    verification_status: VerificationStatus
    city: str
    locality: str | None = None
    location_zone: LocationZone
    service_radius_km: float = Field(..., ge=1.0, le=100.0)
    is_available: bool
    current_workload: int = Field(..., ge=0, le=50)
    max_active_workload: int = Field(..., ge=1, le=50)
    completed_jobs_count: int = Field(default=0, ge=0)
    cancelled_jobs_count: int = Field(default=0, ge=0)
    rating_average: float | None = Field(default=None, ge=1.0, le=5.0)
    rating_count: int = Field(default=0, ge=0)
    distance_km: float = Field(..., ge=0.0, le=100.0)


class HelperProfileRepository(BaseRepository):
    """Async data access repository for the ``helper_profiles`` collection."""

    def __init__(self, database: Any) -> None:
        super().__init__(database, "helper_profiles")

    async def create_profile(
        self,
        user_id: str | ObjectId,
        payload: HelperProfileCreateRequest,
        *,
        verification_status: VerificationStatus = "pending",
        session: Any | None = None,
    ) -> HelperProfileResponse:
        """Create a 1:1 helper profile document for an existing helper user."""
        user_oid = to_object_id(user_id, field_name="user_id")
        now = utc_now()
        doc: dict[str, Any] = {
            **payload.model_dump(),
            "user_id": user_oid,
            "verification_status": verification_status,
            "current_workload": 0,
            "completed_jobs_count": 0,
            "cancelled_jobs_count": 0,
            "rating_average": None,
            "rating_count": 0,
            "completion_rate": None,
            "cancellation_rate": 0.0,
            "avg_response_time_minutes": None,
            "reliability_score": None,
            "is_deleted": False,
            "created_at": now,
            "updated_at": now,
        }
        inserted_id = await self._insert_one(doc, session=session)
        doc["_id"] = inserted_id
        return HelperProfileResponse.model_validate(doc)

    async def find_by_user_id(
        self,
        user_id: str | ObjectId,
        *,
        include_deleted: bool = False,
        session: Any | None = None,
    ) -> HelperProfileResponse | None:
        """Fetch a helper profile by unique ``user_id``."""
        user_oid = to_object_id(user_id, field_name="user_id")
        query: dict[str, Any] = {"user_id": user_oid}
        if not include_deleted:
            query["is_deleted"] = False
        doc = await self._find_one(query, session=session)
        return HelperProfileResponse.model_validate(doc) if doc is not None else None

    async def update_profile_by_user_id(
        self,
        user_id: str | ObjectId,
        update: HelperProfileUpdateRequest,
        *,
        session: Any | None = None,
    ) -> HelperProfileResponse | None:
        """Update permitted client-mutable fields on a non-deleted helper profile."""
        user_oid = to_object_id(user_id, field_name="user_id")
        updates = update.model_dump(exclude_unset=True)
        updates["updated_at"] = utc_now()
        doc = await self._find_one_and_update(
            {"user_id": user_oid, "is_deleted": False},
            {"$set": updates},
            session=session,
        )
        return HelperProfileResponse.model_validate(doc) if doc is not None else None

    async def find_nearby_available_helpers(
        self,
        *,
        skill_key: HelperSkillKey,
        workflow_type: HelperWorkflowType,
        longitude: float,
        latitude: float,
        max_distance_km: float = 25.0,
        verification_status: VerificationStatus | None = None,
        available_only: bool = True,
        limit: int = 50,
        session: Any | None = None,
    ) -> list[NearbyHelperCandidate]:
        """Query nearby available helpers supporting ``skill_key`` and ``workflow_type``."""
        point = GeoJsonPoint(coordinates=(longitude, latitude))
        geo_query: dict[str, Any] = {
            "is_deleted": False,
            "skill_keys": skill_key,
            "preferred_workflows": workflow_type,
        }
        if verification_status is not None:
            geo_query["verification_status"] = verification_status
        if available_only:
            geo_query["is_available"] = True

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
            {"$addFields": {"distance_km": {"$divide": ["$distance_meters", 1000.0]}}},
            {
                "$match": {
                    "$expr": {
                        "$and": [
                            {"$lt": ["$current_workload", "$max_active_workload"]},
                            {"$lte": ["$distance_km", "$service_radius_km"]},
                        ]
                    }
                }
            },
            {"$project": {"location": 0}},
            {"$limit": limit},
        ]
        docs = await self._aggregate(pipeline, limit=limit, session=session)
        return [NearbyHelperCandidate.model_validate(doc) for doc in docs]

    async def find_by_id(
        self,
        profile_id: str | ObjectId,
        *,
        include_deleted: bool = False,
        session: Any | None = None,
    ) -> HelperProfileResponse | None:
        """Fetch a helper profile by MongoDB document ``_id``."""
        oid = to_object_id(profile_id, field_name="profile_id")
        query: dict[str, Any] = {"_id": oid}
        if not include_deleted:
            query["is_deleted"] = False
        doc = await self._find_one(query, session=session)
        return HelperProfileResponse.model_validate(doc) if doc is not None else None

    async def set_availability_by_user_id(
        self,
        user_id: str | ObjectId,
        *,
        is_available: bool,
        session: Any | None = None,
    ) -> HelperProfileResponse | None:
        """Toggle ``is_available`` on a non-deleted helper profile."""
        user_oid = to_object_id(user_id, field_name="user_id")
        doc = await self._find_one_and_update(
            {"user_id": user_oid, "is_deleted": False},
            {"$set": {"is_available": bool(is_available), "updated_at": utc_now()}},
            session=session,
        )
        return HelperProfileResponse.model_validate(doc) if doc is not None else None

    async def increment_workload_conditionally(
        self,
        user_id: str | ObjectId,
        *,
        session: Any | None = None,
    ) -> HelperProfileResponse | None:
        """Atomically increment helper ``current_workload`` if verified, available, and below cap."""
        user_oid = to_object_id(user_id, field_name="user_id")
        doc = await self._find_one_and_update(
            {
                "user_id": user_oid,
                "is_deleted": False,
                "verification_status": "verified",
                "is_available": True,
                "$expr": {"$lt": ["$current_workload", "$max_active_workload"]},
            },
            {
                "$inc": {"current_workload": 1},
                "$set": {"updated_at": utc_now()},
            },
            session=session,
        )
        return HelperProfileResponse.model_validate(doc) if doc is not None else None

    async def decrement_workload_safely(
        self,
        user_id: str | ObjectId,
        *,
        increment_completed: bool = False,
        session: Any | None = None,
    ) -> HelperProfileResponse | None:
        """Decrement helper ``current_workload`` safely and optionally record completion."""
        user_oid = to_object_id(user_id, field_name="user_id")
        inc_doc: dict[str, int] = {"current_workload": -1}
        if increment_completed:
            inc_doc["completed_jobs_count"] = 1
        doc = await self._find_one_and_update(
            {
                "user_id": user_oid,
                "is_deleted": False,
                "current_workload": {"$gt": 0},
            },
            {
                "$inc": inc_doc,
                "$set": {"updated_at": utc_now()},
            },
            session=session,
        )
        if doc is None and increment_completed:
            doc = await self._find_one_and_update(
                {"user_id": user_oid, "is_deleted": False},
                {
                    "$inc": {"completed_jobs_count": 1},
                    "$set": {"updated_at": utc_now()},
                },
                session=session,
            )
        return HelperProfileResponse.model_validate(doc) if doc is not None else None

    async def update_rating_aggregate(
        self,
        user_id: str | ObjectId,
        *,
        rating_average: float,
        rating_count: int,
        session: Any | None = None,
    ) -> HelperProfileResponse | None:
        """Persist recalculated aggregate review rating and count on helper profile."""
        user_oid = to_object_id(user_id, field_name="user_id")
        doc = await self._find_one_and_update(
            {"user_id": user_oid, "is_deleted": False},
            {
                "$set": {
                    "rating_average": round(float(rating_average), 2),
                    "rating_count": int(rating_count),
                    "updated_at": utc_now(),
                }
            },
            session=session,
        )
        return HelperProfileResponse.model_validate(doc) if doc is not None else None

    async def count_matching(
        self,
        *,
        verification_status: VerificationStatus | None = None,
        is_available: bool | None = None,
        session: Any | None = None,
    ) -> int:
        """Count non-deleted helper profiles."""
        query: dict[str, Any] = {"is_deleted": False}
        if verification_status is not None:
            query["verification_status"] = verification_status
        if is_available is not None:
            query["is_available"] = is_available
        return await self._count_documents(query, session=session)

    async def list_for_admin(
        self,
        *,
        verification_status: VerificationStatus | None = None,
        limit: int = 100,
        session: Any | None = None,
    ) -> list[HelperProfileResponse]:
        """List non-deleted helper profiles for admin moderation."""
        query: dict[str, Any] = {"is_deleted": False}
        if verification_status is not None:
            query["verification_status"] = verification_status
        docs = await self._find_many(
            query,
            sort=[("created_at", DESCENDING)],
            limit=limit,
            session=session,
        )
        return [HelperProfileResponse.model_validate(doc) for doc in docs]

    async def update_verification_status(
        self,
        profile_id: str | ObjectId,
        *,
        verification_status: VerificationStatus,
        session: Any | None = None,
    ) -> HelperProfileResponse | None:
        """Update helper verification status by profile ``_id``."""
        oid = to_object_id(profile_id, field_name="profile_id")
        doc = await self._find_one_and_update(
            {"_id": oid, "is_deleted": False},
            {"$set": {"verification_status": verification_status, "updated_at": utc_now()}},
            session=session,
        )
        return HelperProfileResponse.model_validate(doc) if doc is not None else None
