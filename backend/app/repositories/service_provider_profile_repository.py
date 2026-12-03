"""Asynchronous repository for ``service_provider_profiles`` discovery and queries."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from ..schemas.service_provider_profile import (
    ServiceProviderProfileCreateRequest,
    ServiceProviderProfileResponse,
    ServiceProviderProfileUpdateRequest,
)
from ..schemas.user import PyObjectIdStr
from ..schemas.worker_common import (
    SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL,
    GeoJsonPoint,
    LocationZone,
    ServiceProviderCategoryKey,
    VerificationStatus,
)
from .base import BaseRepository, to_object_id, utc_now


class NearbyProviderCandidate(BaseModel):
    """Privacy-preserving provider projection returned by geo discovery queries.

    Deliberately excludes exact ``location.coordinates`` so unaccepted candidate
    feeds expose only ``distance_km``, ``city``, and ``locality`` per Section 6.
    """

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    user_id: PyObjectIdStr
    primary_category_key: ServiceProviderCategoryKey
    category_keys: list[ServiceProviderCategoryKey]
    skills: list[str]
    bio: str | None = None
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
    completion_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    cancellation_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    avg_response_time_minutes: float | None = Field(default=None, ge=0.0, le=1440.0)
    reliability_score: float | None = Field(default=None, ge=0.0, le=1.0)
    distance_km: float = Field(..., ge=0.0, le=100.0)


class ServiceProviderProfileRepository(BaseRepository):
    """Async data access repository for the ``service_provider_profiles`` collection."""

    def __init__(self, database: Any) -> None:
        super().__init__(database, "service_provider_profiles")

    async def create_profile(
        self,
        user_id: str | ObjectId,
        payload: ServiceProviderProfileCreateRequest,
        *,
        verification_status: VerificationStatus = "pending",
        session: Any | None = None,
    ) -> ServiceProviderProfileResponse:
        """Create a 1:1 service provider profile document for an existing user."""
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
        return ServiceProviderProfileResponse.model_validate(doc)

    async def find_by_id(
        self,
        profile_id: str | ObjectId,
        *,
        include_deleted: bool = False,
        session: Any | None = None,
    ) -> ServiceProviderProfileResponse | None:
        """Fetch a service provider profile by its primary ``_id``."""
        oid = to_object_id(profile_id, field_name="profile_id")
        query: dict[str, Any] = {"_id": oid}
        if not include_deleted:
            query["is_deleted"] = False
        doc = await self._find_one(query, session=session)
        return ServiceProviderProfileResponse.model_validate(doc) if doc is not None else None

    async def find_by_user_id(
        self,
        user_id: str | ObjectId,
        *,
        include_deleted: bool = False,
        session: Any | None = None,
    ) -> ServiceProviderProfileResponse | None:
        """Fetch a service provider profile by unique ``user_id``."""
        user_oid = to_object_id(user_id, field_name="user_id")
        query: dict[str, Any] = {"user_id": user_oid}
        if not include_deleted:
            query["is_deleted"] = False
        doc = await self._find_one(query, session=session)
        return ServiceProviderProfileResponse.model_validate(doc) if doc is not None else None

    async def update_profile_by_user_id(
        self,
        user_id: str | ObjectId,
        update: ServiceProviderProfileUpdateRequest,
        *,
        session: Any | None = None,
    ) -> ServiceProviderProfileResponse | None:
        """Update permitted client-mutable fields on a non-deleted provider profile."""
        user_oid = to_object_id(user_id, field_name="user_id")
        updates = update.model_dump(exclude_unset=True)
        updates["updated_at"] = utc_now()
        doc = await self._find_one_and_update(
            {"user_id": user_oid, "is_deleted": False},
            {"$set": updates},
            session=session,
        )
        return ServiceProviderProfileResponse.model_validate(doc) if doc is not None else None

    async def find_by_category_and_availability(
        self,
        category_key: ServiceProviderCategoryKey,
        *,
        is_available: bool = True,
        verification_status: VerificationStatus | None = "verified",
        with_remaining_capacity: bool = False,
        include_deleted: bool = False,
        limit: int = 50,
        skip: int = 0,
        session: Any | None = None,
    ) -> list[ServiceProviderProfileResponse]:
        """Query providers by canonical trade key and availability using the discovery index."""
        if category_key not in SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL:
            raise ValueError(f"Unsupported provider category_key '{category_key}'.")

        query: dict[str, Any] = {
            "category_keys": category_key,
            "is_available": is_available,
        }
        if verification_status is not None:
            query["verification_status"] = verification_status
        if not include_deleted:
            query["is_deleted"] = False
        if with_remaining_capacity:
            query["$expr"] = {"$lt": ["$current_workload", "$max_active_workload"]}

        docs = await self._find_many(query, skip=skip, limit=limit, session=session)
        return [ServiceProviderProfileResponse.model_validate(doc) for doc in docs]

    async def find_nearby_available_providers(
        self,
        *,
        category_key: ServiceProviderCategoryKey,
        longitude: float,
        latitude: float,
        max_distance_km: float = 25.0,
        verification_status: VerificationStatus = "verified",
        available_only: bool = True,
        limit: int = 50,
        session: Any | None = None,
    ) -> list[NearbyProviderCandidate]:
        """Run Section 6 ``$geoNear`` bidirectional-radius and workload aggregation."""
        if category_key not in SERVICE_PROVIDER_CATEGORY_KEY_TO_LABEL:
            raise ValueError(f"Unsupported provider category_key '{category_key}'.")
        if max_distance_km <= 0.0 or max_distance_km > 100.0:
            raise ValueError("max_distance_km must be > 0.0 and <= 100.0.")

        # Validate [longitude, latitude] order and bounds before building $geoNear
        point = GeoJsonPoint(coordinates=(longitude, latitude))

        geo_query: dict[str, Any] = {
            "is_deleted": False,
            "verification_status": verification_status,
            "category_keys": category_key,
        }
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
            {
                "$addFields": {
                    "distance_km": {"$divide": ["$distance_meters", 1000.0]},
                }
            },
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
        return [NearbyProviderCandidate.model_validate(doc) for doc in docs]
