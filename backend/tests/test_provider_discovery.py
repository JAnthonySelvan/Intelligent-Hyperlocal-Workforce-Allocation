"""Isolated service and API route tests for Task 10.3 provider discovery.

Uses an in-memory async MongoDB simulator supporting Haversine ``$geoNear``
aggregation without connecting to live Atlas or running a live ML server.
"""

from __future__ import annotations

import asyncio
import copy
import math
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import backend.app.services as services_pkg
from backend.app.core.config import Settings
from backend.app.core.security import create_access_token
from backend.app.db.connection import MongoDatabaseManager

_TEST_JWT_SECRET = "test-jwt-secret-key-at-least-32-chars!"
_DEMO_CUSTOMER_EMAIL = "ananya.customer@demo.hyperlocal.invalid"
from backend.app.main import create_app
from backend.app.repositories.service_category_repository import (
    ServiceCategoryRepository,
)
from backend.app.repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from backend.app.repositories.service_request_repository import ServiceRequestRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.services.provider_discovery_service import (
    DiscoveryAuthorizationError,
    InvalidDiscoveryRequestError,
    ProviderDiscoveryResult,
    ProviderDiscoveryService,
    RequestNotEligibleForDiscoveryError,
    ServiceRequestNotFoundError,
)


def _haversine_meters(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    earth_radius_m = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * earth_radius_m * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


class _InMemoryDiscoveryCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        if length is None:
            return copy.deepcopy(self._docs)
        return copy.deepcopy(self._docs[:length])


class _InMemoryDiscoveryCollection:
    def __init__(self, name: str) -> None:
        self.name = name
        self.docs: list[dict[str, Any]] = []

    @staticmethod
    def _matches(doc: dict[str, Any], query: dict[str, Any]) -> bool:
        for key, expected in query.items():
            val = doc.get(key)
            if isinstance(expected, dict):
                if "$ne" in expected and val == expected["$ne"]:
                    return False
            elif isinstance(val, list):
                if expected not in val:
                    return False
            elif val != expected:
                return False
        return True

    async def find_one(
        self,
        query: dict[str, Any],
        *,
        projection: dict[str, int] | None = None,
    ) -> dict[str, Any] | None:
        for existing in self.docs:
            if self._matches(existing, query):
                copied = copy.deepcopy(existing)
                if projection:
                    excluded = {k for k, v in projection.items() if v == 0}
                    if excluded:
                        return {k: v for k, v in copied.items() if k not in excluded}
                    included = {k for k, v in projection.items() if v == 1}
                    res = {k: copied[k] for k in included if k in copied}
                    if projection.get("_id", 1) != 0:
                        res["_id"] = copied["_id"]
                    return res
                return copied
        return None

    async def aggregate(self, pipeline: list[dict[str, Any]]) -> _InMemoryDiscoveryCursor:
        docs = copy.deepcopy(self.docs)
        for stage in pipeline:
            if "$geoNear" in stage:
                spec = stage["$geoNear"]
                near_lon, near_lat = spec["near"]["coordinates"]
                max_m = float(spec["maxDistance"])
                geo_query = dict(spec.get("query", {}))
                filtered: list[dict[str, Any]] = []
                for doc in docs:
                    if not self._matches(doc, geo_query):
                        continue
                    lon, lat = doc["location"]["coordinates"]
                    dist_m = _haversine_meters(near_lon, near_lat, lon, lat)
                    if dist_m <= max_m:
                        doc[spec["distanceField"]] = dist_m
                        filtered.append(doc)
                filtered.sort(key=lambda item: float(item[spec["distanceField"]]))
                docs = filtered
            elif "$addFields" in stage:
                for doc in docs:
                    doc["distance_km"] = doc["distance_meters"] / 1000.0
            elif "$match" in stage:
                docs = [
                    doc
                    for doc in docs
                    if doc["current_workload"] < doc["max_active_workload"]
                    and doc["distance_km"] <= doc["service_radius_km"]
                ]
            elif "$project" in stage:
                excluded = {k for k, v in stage["$project"].items() if v == 0}
                docs = [{k: v for k, v in doc.items() if k not in excluded} for doc in docs]
            elif "$limit" in stage:
                docs = docs[: int(stage["$limit"])]
        return _InMemoryDiscoveryCursor(docs)


class _InMemoryDiscoveryDatabase:
    def __init__(self, name: str = "hyperlocal_workforce") -> None:
        self.name = name
        self._collections: dict[str, _InMemoryDiscoveryCollection] = {}

    def __getitem__(self, name: str) -> _InMemoryDiscoveryCollection:
        if name not in self._collections:
            self._collections[name] = _InMemoryDiscoveryCollection(name)
        return self._collections[name]


def _make_mock_client(db: _InMemoryDiscoveryDatabase) -> MagicMock:
    client = MagicMock()
    admin_db = MagicMock()
    admin_db.command = AsyncMock(return_value={"ok": 1.0})
    client.admin = admin_db
    client.__getitem__ = MagicMock(return_value=db)
    client.close = AsyncMock(return_value=None)
    return client


def _user_doc(
    *,
    user_id: ObjectId,
    role: str,
    full_name: str,
    email: str,
    phone: str,
    account_status: str = "active",
    deleted_at: datetime | None = None,
) -> dict[str, Any]:
    now = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
    return {
        "_id": user_id,
        "role": role,
        "full_name": full_name,
        "email": email,
        "phone": phone,
        "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHQ$dummyhashvalue",
        "email_verified": True,
        "phone_verified": True,
        "account_status": account_status,
        "default_location": {
            "type": "Point",
            "coordinates": [80.2496, 13.0102],
            "city": "Chennai",
            "locality": "Private Street",
            "postal_code": "600032",
        },
        "profile_completed": True,
        "last_login_at": None,
        "deleted_at": deleted_at,
        "created_at": now,
        "updated_at": now,
    }


def _category_doc(canonical_key: str, display_name: str, *, is_active: bool = True) -> dict[str, Any]:
    now = datetime(2026, 12, 3, 0, 0, tzinfo=UTC)
    return {
        "_id": ObjectId(),
        "canonical_key": canonical_key,
        "display_name": display_name,
        "worker_type": "service_provider",
        "description": f"Authorized category for {display_name}.",
        "supported_workflows": ["customer_to_provider"],
        "model1_label": "Cleaning" if canonical_key == "cleaning_service" else display_name,
        "model3_task_skill": None,
        "model4_category": display_name,
        "model4_supported_workflows": ["customer_to_provider"],
        "esco_reference": None,
        "is_active": is_active,
        "created_at": now,
        "updated_at": now,
    }


def _provider_profile_doc(
    *,
    profile_id: ObjectId,
    user_id: ObjectId,
    primary_category_key: str,
    category_keys: list[str],
    skills: list[str],
    coordinates: list[float],
    locality: str,
    service_radius_km: float = 15.0,
    experience_years: float = 5.0,
    is_available: bool = True,
    verification_status: str = "verified",
    current_workload: int = 0,
    max_active_workload: int = 3,
    rating_average: float | None = None,
    rating_count: int = 0,
    completed_jobs_count: int = 0,
    is_deleted: bool = False,
) -> dict[str, Any]:
    now = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
    return {
        "_id": profile_id,
        "user_id": user_id,
        "primary_category_key": primary_category_key,
        "category_keys": category_keys,
        "skills": skills,
        "bio": f"Verified {primary_category_key} specialist serving Chennai.",
        "experience_years": experience_years,
        "verification_status": verification_status,
        "location": {"type": "Point", "coordinates": coordinates},
        "city": "Chennai",
        "locality": locality,
        "location_zone": "Urban",
        "service_radius_km": service_radius_km,
        "is_available": is_available,
        "weekly_schedule": [],
        "current_workload": current_workload,
        "max_active_workload": max_active_workload,
        "completed_jobs_count": completed_jobs_count,
        "cancelled_jobs_count": 0,
        "rating_average": rating_average,
        "rating_count": rating_count,
        "completion_rate": 1.0 if completed_jobs_count > 0 else None,
        "cancellation_rate": 0.0,
        "avg_response_time_minutes": 10.0 if completed_jobs_count > 0 else None,
        "reliability_score": 0.95 if completed_jobs_count > 0 else None,
        "is_deleted": is_deleted,
        "created_at": now,
        "updated_at": now,
    }


def _service_request_doc(
    *,
    request_id: ObjectId,
    requester_id: ObjectId,
    workflow_type: str = "customer_to_provider",
    canonical_category_key: str | None = "electrician",
    selected_service_category: str | None = "Electrician",
    status_value: str = "open",
    coordinates: list[float] | None = None,
    ml_classification: dict[str, Any] | None = None,
) -> dict[str, Any]:
    now = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
    start = now + timedelta(days=1)
    return {
        "_id": request_id,
        "requester_id": requester_id,
        "workflow_type": workflow_type,
        "request_text": "Main MCB keeps tripping whenever kitchen switchboard is turned on.",
        "ml_classification": ml_classification,
        "canonical_category_key": canonical_category_key,
        "selected_service_category": selected_service_category,
        "task_complexity": "Medium",
        "expected_duration_hours": 2.0,
        "number_of_workers": 1,
        "urgency": "Urgent",
        "material_required": True,
        "location": {"type": "Point", "coordinates": coordinates or [80.2496, 13.0102]},
        "address": {
            "city": "Chennai",
            "locality": "Guindy",
            "postal_code": "600032",
            "street_line": "14 Secret Customer Lane",
            "location_zone": "Urban",
        },
        "scheduled_start": start,
        "scheduled_end": start + timedelta(hours=2),
        "status": status_value,
        "price_range_estimate": None,
        "selected_booking_id": None,
        "linked_helper_requirement_id": None,
        "is_deleted": False,
        "created_at": now,
        "updated_at": now,
    }


def _build_fixture_db() -> tuple[_InMemoryDiscoveryDatabase, dict[str, ObjectId]]:
    db = _InMemoryDiscoveryDatabase()
    ids = {
        "customer_id": ObjectId("67502a000000000000000101"),
        "other_customer_id": ObjectId("67502a000000000000000199"),
        "elec_near_user": ObjectId("67502a000000000000000201"),
        "elec_mid_user": ObjectId("67502a000000000000000202"),
        "plumber_only_user": ObjectId("67502a000000000000000203"),
        "unavailable_elec_user": ObjectId("67502a000000000000000204"),
        "pending_elec_user": ObjectId("67502a000000000000000205"),
        "full_workload_elec_user": ObjectId("67502a000000000000000206"),
        "small_radius_elec_user": ObjectId("67502a000000000000000207"),
        "suspended_elec_user": ObjectId("67502a000000000000000208"),
        "far_elec_user": ObjectId("67502a000000000000000209"),
        "open_elec_request_id": ObjectId("67502e000000000000000501"),
        "open_carpenter_request_id": ObjectId("67502e000000000000000502"),
        "c2h_request_id": ObjectId("67502e000000000000000503"),
        "clarify_request_id": ObjectId("67502e000000000000000504"),
        "draft_request_id": ObjectId("67502e000000000000000505"),
    }

    db["service_categories"].docs.extend(
        [
            _category_doc("electrician", "Electrician"),
            _category_doc("plumber", "Plumber"),
            _category_doc("carpenter", "Carpenter"),
        ]
    )

    db["users"].docs.extend(
        [
            _user_doc(
                user_id=ids["customer_id"],
                role="customer",
                full_name="Ananya Krishnan",
                email=_DEMO_CUSTOMER_EMAIL,
                phone="+919800001001",
            ),
            _user_doc(
                user_id=ids["other_customer_id"],
                role="customer",
                full_name="Other Customer",
                email="other.customer@example.invalid",
                phone="+919800001099",
            ),
            _user_doc(
                user_id=ids["elec_near_user"],
                role="provider",
                full_name="Karthik Subramanian",
                email="karthik.elec@example.invalid",
                phone="+919800002001",
            ),
            _user_doc(
                user_id=ids["elec_mid_user"],
                role="provider",
                full_name="Ramesh Venkat",
                email="ramesh.elec@example.invalid",
                phone="+919800002002",
            ),
            _user_doc(
                user_id=ids["plumber_only_user"],
                role="provider",
                full_name="Meenakshi Plumber",
                email="meenakshi.plumb@example.invalid",
                phone="+919800002003",
            ),
            _user_doc(
                user_id=ids["unavailable_elec_user"],
                role="provider",
                full_name="Unavailable Electrician",
                email="unavail.elec@example.invalid",
                phone="+919800002004",
            ),
            _user_doc(
                user_id=ids["pending_elec_user"],
                role="provider",
                full_name="Pending Electrician",
                email="pending.elec@example.invalid",
                phone="+919800002005",
            ),
            _user_doc(
                user_id=ids["full_workload_elec_user"],
                role="provider",
                full_name="Busy Electrician",
                email="busy.elec@example.invalid",
                phone="+919800002006",
            ),
            _user_doc(
                user_id=ids["small_radius_elec_user"],
                role="provider",
                full_name="Small Radius Electrician",
                email="smallradius.elec@example.invalid",
                phone="+919800002007",
            ),
            _user_doc(
                user_id=ids["suspended_elec_user"],
                role="provider",
                full_name="Suspended Electrician",
                email="suspended.elec@example.invalid",
                phone="+919800002008",
                account_status="suspended",
            ),
            _user_doc(
                user_id=ids["far_elec_user"],
                role="provider",
                full_name="Far Electrician",
                email="far.elec@example.invalid",
                phone="+919800002009",
            ),
        ]
    )

    db["service_provider_profiles"].docs.extend(
        [
            # Eligible #1 (~0.84 km, Adyar, cold-start rating_average=None)
            _provider_profile_doc(
                profile_id=ObjectId("67502b000000000000000301"),
                user_id=ids["elec_near_user"],
                primary_category_key="electrician",
                category_keys=["electrician", "ac_technician"],
                skills=["MCB fault diagnostics", "Ceiling fan installation"],
                coordinates=[80.2565, 13.0067],
                locality="Adyar",
                experience_years=6.5,
                rating_average=None,
                rating_count=0,
            ),
            # Eligible #2 (~4.2 km, T. Nagar, actual rating_average=4.8)
            _provider_profile_doc(
                profile_id=ObjectId("67502b000000000000000302"),
                user_id=ids["elec_mid_user"],
                primary_category_key="electrician",
                category_keys=["electrician"],
                skills=["House rewiring", "Switchboard repair"],
                coordinates=[80.2206, 13.0358],
                locality="T. Nagar",
                service_radius_km=12.0,
                experience_years=9.0,
                current_workload=1,
                max_active_workload=4,
                rating_average=4.8,
                rating_count=14,
                completed_jobs_count=20,
            ),
            # Non-matching category (plumber only)
            _provider_profile_doc(
                profile_id=ObjectId("67502b000000000000000303"),
                user_id=ids["plumber_only_user"],
                primary_category_key="plumber",
                category_keys=["plumber"],
                skills=["Pipe leak repair"],
                coordinates=[80.251, 13.011],
                locality="Guindy",
            ),
            # Inactive / unavailable (is_available=False)
            _provider_profile_doc(
                profile_id=ObjectId("67502b000000000000000304"),
                user_id=ids["unavailable_elec_user"],
                primary_category_key="electrician",
                category_keys=["electrician"],
                skills=["Wiring"],
                coordinates=[80.251, 13.011],
                locality="Guindy",
                is_available=False,
            ),
            # Unverified (verification_status="pending")
            _provider_profile_doc(
                profile_id=ObjectId("67502b000000000000000305"),
                user_id=ids["pending_elec_user"],
                primary_category_key="electrician",
                category_keys=["electrician"],
                skills=["Wiring"],
                coordinates=[80.251, 13.011],
                locality="Guindy",
                verification_status="pending",
            ),
            # Full workload (current_workload == max_active_workload)
            _provider_profile_doc(
                profile_id=ObjectId("67502b000000000000000306"),
                user_id=ids["full_workload_elec_user"],
                primary_category_key="electrician",
                category_keys=["electrician"],
                skills=["Wiring"],
                coordinates=[80.251, 13.011],
                locality="Guindy",
                current_workload=2,
                max_active_workload=2,
            ),
            # Bidirectional radius excluded (~4.2 km away but service_radius_km=2.0)
            _provider_profile_doc(
                profile_id=ObjectId("67502b000000000000000307"),
                user_id=ids["small_radius_elec_user"],
                primary_category_key="electrician",
                category_keys=["electrician"],
                skills=["Wiring"],
                coordinates=[80.2206, 13.0358],
                locality="T. Nagar",
                service_radius_km=2.0,
            ),
            # Inactive user account (users.account_status="suspended")
            _provider_profile_doc(
                profile_id=ObjectId("67502b000000000000000308"),
                user_id=ids["suspended_elec_user"],
                primary_category_key="electrician",
                category_keys=["electrician"],
                skills=["Wiring"],
                coordinates=[80.251, 13.011],
                locality="Guindy",
            ),
            # Outside max_distance_km=25.0 (~38 km away)
            _provider_profile_doc(
                profile_id=ObjectId("67502b000000000000000309"),
                user_id=ids["far_elec_user"],
                primary_category_key="electrician",
                category_keys=["electrician"],
                skills=["Wiring"],
                coordinates=[79.9000, 12.8300],
                locality="Chengalpattu",
                service_radius_km=50.0,
            ),
        ]
    )

    db["service_requests"].docs.extend(
        [
            _service_request_doc(
                request_id=ids["open_elec_request_id"],
                requester_id=ids["customer_id"],
                canonical_category_key="electrician",
                selected_service_category="Electrician",
                status_value="open",
            ),
            _service_request_doc(
                request_id=ids["open_carpenter_request_id"],
                requester_id=ids["customer_id"],
                canonical_category_key="carpenter",
                selected_service_category="Carpenter",
                status_value="open",
            ),
            _service_request_doc(
                request_id=ids["c2h_request_id"],
                requester_id=ids["customer_id"],
                workflow_type="customer_to_helper",
                canonical_category_key="furniture_moving",
                selected_service_category="Furniture Moving",
                status_value="open",
            ),
            _service_request_doc(
                request_id=ids["clarify_request_id"],
                requester_id=ids["customer_id"],
                canonical_category_key=None,
                selected_service_category=None,
                status_value="needs_clarification",
                ml_classification={
                    "predicted_category": "Electrician",
                    "confidence": 0.43,
                    "probabilities": {"Electrician": 0.43, "Plumber": 0.40},
                    "status": "ambiguous",
                    "needs_clarification": True,
                    "secondary_categories": ["Plumber"],
                    "clarification_reason": "Please clarify.",
                    "model_version": "1.0.0",
                    "classified_at": datetime(2026, 12, 3, 12, 0, tzinfo=UTC),
                },
            ),
            _service_request_doc(
                request_id=ids["draft_request_id"],
                requester_id=ids["customer_id"],
                canonical_category_key="electrician",
                selected_service_category="Electrician",
                status_value="draft",
            ),
        ]
    )
    return db, ids


def _make_service(db: _InMemoryDiscoveryDatabase) -> ProviderDiscoveryService:
    return ProviderDiscoveryService(
        user_repository=UserRepository(db),
        service_category_repository=ServiceCategoryRepository(db),
        service_request_repository=ServiceRequestRepository(db),
        service_provider_profile_repository=ServiceProviderProfileRepository(db),
    )


def test_discover_multiple_eligible_providers_with_distance_and_privacy() -> None:
    db, ids = _build_fixture_db()
    service = _make_service(db)

    result = asyncio.run(
        service.discover_providers_for_request(
            request_id=ids["open_elec_request_id"],
            customer_id=ids["customer_id"],
        )
    )

    assert isinstance(result, ProviderDiscoveryResult)
    assert result.service_request_id == str(ids["open_elec_request_id"])
    assert result.canonical_category_key == "electrician"
    assert result.selected_service_category == "Electrician"
    assert result.matching_provider_count == 2
    assert len(result.providers) == 2

    # Nearest-first Haversine ordering from [80.2496, 13.0102]
    first, second = result.providers
    assert first.provider_id == str(ids["elec_near_user"])
    assert first.display_name == "Karthik Subramanian"
    assert first.relevant_skills == ["MCB fault diagnostics", "Ceiling fan installation"]
    assert first.experience_years == 6.5
    assert first.rating_average is None  # Cold-start unrated provider returns None, never 0.0
    assert first.rating_count == 0
    assert first.is_available is True
    assert first.remaining_capacity == 3
    expected_d1 = _haversine_meters(80.2496, 13.0102, 80.2565, 13.0067) / 1000.0
    assert first.distance_km == pytest.approx(expected_d1, rel=1e-6)

    assert second.provider_id == str(ids["elec_mid_user"])
    assert second.display_name == "Ramesh Venkat"
    assert second.rating_average == 4.8
    assert second.rating_count == 14
    assert second.remaining_capacity == 3
    expected_d2 = _haversine_meters(80.2496, 13.0102, 80.2206, 13.0358) / 1000.0
    assert second.distance_km == pytest.approx(expected_d2, rel=1e-6)
    assert first.distance_km < second.distance_km

    # Tight max_distance_km excludes further eligible provider
    tight = asyncio.run(
        service.discover_providers_for_request(
            request_id=ids["open_elec_request_id"],
            customer_id=ids["customer_id"],
            max_distance_km=2.0,
        )
    )
    assert tight.matching_provider_count == 1
    assert tight.providers[0].provider_id == str(ids["elec_near_user"])

    # Verify zero privacy leakage and zero fake ML ranking fields in serialized payload
    dumped = result.model_dump_json()
    for sensitive in (
        "+919800002001",
        "+919800002002",
        "karthik.elec@example.invalid",
        "ramesh.elec@example.invalid",
        "argon2id",
        "Private Street",
        "80.2565",
        "13.0067",
        "recommendation_score",
        "rank_score",
        "suitability_score",
    ):
        assert sensitive not in dumped

    assert "ProviderDiscoveryService" in services_pkg.__all__


def test_discovery_returns_empty_list_when_no_matching_providers_exist() -> None:
    db, ids = _build_fixture_db()
    service = _make_service(db)

    result = asyncio.run(
        service.discover_providers_for_request(
            request_id=ids["open_carpenter_request_id"],
            customer_id=ids["customer_id"],
        )
    )
    assert result.canonical_category_key == "carpenter"
    assert result.matching_provider_count == 0
    assert result.providers == []


def test_discovery_service_rejections_for_ownership_workflow_clarification_and_ids() -> None:
    db, ids = _build_fixture_db()
    service = _make_service(db)

    # Wrong customer (ownership mismatch)
    with pytest.raises(DiscoveryAuthorizationError):
        asyncio.run(
            service.discover_providers_for_request(
                request_id=ids["open_elec_request_id"],
                customer_id=ids["other_customer_id"],
            )
        )

    # Wrong workflow (customer_to_helper)
    with pytest.raises(InvalidDiscoveryRequestError):
        asyncio.run(
            service.discover_providers_for_request(
                request_id=ids["c2h_request_id"],
                customer_id=ids["customer_id"],
            )
        )

    # Clarification-required and non-open draft requests
    for blocked_id in (ids["clarify_request_id"], ids["draft_request_id"]):
        with pytest.raises(RequestNotEligibleForDiscoveryError):
            asyncio.run(
                service.discover_providers_for_request(
                    request_id=blocked_id,
                    customer_id=ids["customer_id"],
                )
            )

    # Invalid request ID format vs nonexistent ObjectId
    with pytest.raises(InvalidDiscoveryRequestError):
        asyncio.run(
            service.discover_providers_for_request(
                request_id="bad-object-id",
                customer_id=ids["customer_id"],
            )
        )

    with pytest.raises(ServiceRequestNotFoundError):
        asyncio.run(
            service.discover_providers_for_request(
                request_id=str(ObjectId()),
                customer_id=ids["customer_id"],
            )
        )


def test_get_providers_api_route_success_and_error_mappings() -> None:
    db, ids = _build_fixture_db()
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: _make_mock_client(db),
    )
    dev_settings = Settings(
        app_env="development",
        mongodb_database="hyperlocal_workforce",
        jwt_secret_key=_TEST_JWT_SECRET,
    )
    app = create_app(settings=dev_settings, db_manager=manager)
    owner_token = create_access_token(
        user_id=str(ids["customer_id"]),
        role="customer",
        secret_key=_TEST_JWT_SECRET,
    )
    owner_headers = {"Authorization": f"Bearer {owner_token}"}

    with TestClient(app) as client:
        # 0. Unauthenticated request -> 401 Unauthorized
        unauth_res = client.get(f"/api/v1/service-requests/{ids['open_elec_request_id']}/providers")
        assert unauth_res.status_code == 401

        # 1. Success -> 200 OK with privacy-safe providers
        ok_res = client.get(
            f"/api/v1/service-requests/{ids['open_elec_request_id']}/providers",
            headers=owner_headers,
        )
        assert ok_res.status_code == 200
        body = ok_res.json()
        assert body["service_request_id"] == str(ids["open_elec_request_id"])
        assert body["canonical_category_key"] == "electrician"
        assert body["matching_provider_count"] == 2
        assert len(body["providers"]) == 2
        assert body["providers"][0]["rating_average"] is None
        assert body["providers"][1]["rating_average"] == 4.8
        assert "phone" not in ok_res.text
        assert "email" not in ok_res.text

        # 2. No matching providers -> 200 OK empty list
        empty_res = client.get(
            f"/api/v1/service-requests/{ids['open_carpenter_request_id']}/providers",
            headers=owner_headers,
        )
        assert empty_res.status_code == 200
        assert empty_res.json()["matching_provider_count"] == 0
        assert empty_res.json()["providers"] == []

        # 3. Clarification-required request -> 409 Conflict
        clarify_res = client.get(
            f"/api/v1/service-requests/{ids['clarify_request_id']}/providers",
            headers=owner_headers,
        )
        assert clarify_res.status_code == 409

        # 4. Wrong workflow -> 422
        wf_res = client.get(
            f"/api/v1/service-requests/{ids['c2h_request_id']}/providers",
            headers=owner_headers,
        )
        assert wf_res.status_code == 422

        # 5. Invalid ObjectId -> 422; nonexistent ObjectId -> 404
        bad_id_res = client.get(
            "/api/v1/service-requests/not-an-id/providers",
            headers=owner_headers,
        )
        assert bad_id_res.status_code == 422
        missing_res = client.get(
            f"/api/v1/service-requests/{ObjectId()}/providers",
            headers=owner_headers,
        )
        assert missing_res.status_code == 404

        # 6. Arbitrary frontend customer_id query param -> 422
        spoof_res = client.get(
            f"/api/v1/service-requests/{ids['open_elec_request_id']}/providers"
            f"?customer_id={ids['other_customer_id']}",
            headers=owner_headers,
        )
        assert spoof_res.status_code == 422

        # 7. Authenticated as another customer -> 403 Forbidden
        other_token = create_access_token(
            user_id=str(ids["other_customer_id"]),
            role="customer",
            secret_key=_TEST_JWT_SECRET,
        )
        owner_res = client.get(
            f"/api/v1/service-requests/{ids['open_elec_request_id']}/providers",
            headers={"Authorization": f"Bearer {other_token}"},
        )
        assert owner_res.status_code == 403
