"""Isolated unit tests for the Step 6 demo-first async MongoDB repositories.

All tests execute against an in-memory/mocked PyMongo async database simulator
matching PyMongo 4.x AsyncCollection signatures cleanly without touching Atlas.
"""

from __future__ import annotations

import asyncio
import copy
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError, OperationFailure

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import backend.app.repositories as repos_pkg
from backend.app.repositories.base import (
    DatabaseOperationError,
    DuplicateKeyRepositoryError,
    InvalidIdentifierError,
    RepositoryError,
)
from backend.app.repositories.booking_repository import BookingCreateRecord, BookingRepository
from backend.app.repositories.service_category_repository import ServiceCategoryRepository
from backend.app.repositories.service_provider_profile_repository import (
    NearbyProviderCandidate,
    ServiceProviderProfileRepository,
)
from backend.app.repositories.service_request_repository import ServiceRequestRepository
from backend.app.repositories.user_repository import UserCreateRecord, UserRepository
from backend.app.schemas.booking import BookingServiceLocation
from backend.app.schemas.service_category import (
    ServiceCategoryCreateRequest,
    ServiceCategoryUpdateRequest,
)
from backend.app.schemas.service_provider_profile import (
    ServiceProviderProfileCreateRequest,
    ServiceProviderProfileUpdateRequest,
)
from backend.app.schemas.service_request import (
    ServiceRequestAddress,
    ServiceRequestCreateRequest,
    ServiceRequestMLClassification,
    ServiceRequestUpdateRequest,
)
from backend.app.schemas.user import UserLocation, UserUpdateRequest
from backend.app.schemas.worker_common import GeoJsonPoint


def _get_nested(doc: dict[str, Any], dotted_key: str) -> tuple[bool, Any]:
    cur: Any = doc
    for part in dotted_key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False, None
        cur = cur[part]
    return True, cur


def _set_nested(doc: dict[str, Any], dotted_key: str, value: Any) -> None:
    parts = dotted_key.split(".")
    cur = doc
    for part in parts[:-1]:
        if part not in cur or not isinstance(cur[part], dict):
            cur[part] = {}
        cur = cur[part]
    cur[parts[-1]] = copy.deepcopy(value)


def _matches_expr(doc: dict[str, Any], expr: dict[str, Any]) -> bool:
    def _eval(node: Any) -> Any:
        if isinstance(node, str) and node.startswith("$"):
            return _get_nested(doc, node[1:])[1]
        if isinstance(node, dict):
            if "$and" in node:
                return all(bool(_eval(item)) for item in node["$and"])
            if "$lt" in node:
                left, right = node["$lt"]
                return _eval(left) < _eval(right)
            if "$lte" in node:
                left, right = node["$lte"]
                return _eval(left) <= _eval(right)
        return node

    return bool(_eval(expr))


def _matches_filter(doc: dict[str, Any], query: dict[str, Any]) -> bool:
    for key, expected in query.items():
        if key == "$expr":
            if not _matches_expr(doc, expected):
                return False
            continue
        present, val = _get_nested(doc, key)
        if isinstance(expected, dict):
            for op, target in expected.items():
                if op == "$ne":
                    if val == target:
                        return False
                elif op == "$in":
                    if not present or val not in target:
                        return False
                elif op == "$lt":
                    if not present or val is None or not (val < target):
                        return False
                elif op == "$gt":
                    if not present or val is None or not (val > target):
                        return False
                elif op == "$type":
                    if target == "string" and not isinstance(val, str):
                        return False
                    if target == "objectId" and not isinstance(val, ObjectId):
                        return False
                else:
                    raise AssertionError(f"Unsupported filter operator '{op}' in mock.")
        else:
            if isinstance(val, list):
                if expected not in val:
                    return False
            elif not present or val != expected:
                return False
    return True


def _apply_projection(doc: dict[str, Any], projection: dict[str, int] | None) -> dict[str, Any]:
    copied = copy.deepcopy(doc)
    if not projection:
        return copied
    if any(v == 1 for v in projection.values()):
        res: dict[str, Any] = {}
        if projection.get("_id", 1) != 0 and "_id" in copied:
            res["_id"] = copied["_id"]
        for k, include in projection.items():
            if include == 1 and k in copied:
                res[k] = copied[k]
        return res
    for k, include in projection.items():
        if include == 0:
            copied.pop(k, None)
    return copied


def _haversine_meters(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class _FakeAsyncCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, key_list: list[tuple[str, int]]) -> "_FakeAsyncCursor":
        for field_name, direction in reversed(key_list):
            self._docs.sort(
                key=lambda d: _get_nested(d, field_name)[1],
                reverse=(direction == DESCENDING),
            )
        return self

    def skip(self, count: int) -> "_FakeAsyncCursor":
        self._docs = self._docs[count:]
        return self

    def limit(self, count: int) -> "_FakeAsyncCursor":
        self._docs = self._docs[:count]
        return self

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        if length is None:
            return copy.deepcopy(self._docs)
        return copy.deepcopy(self._docs[:length])


class _FakeAsyncCollection:
    """In-memory async MongoDB collection simulating PyMongo 4.x AsyncCollection."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.docs: list[dict[str, Any]] = []
        self.recorded_find_projections: list[dict[str, int] | None] = []
        self.recorded_pipelines: list[list[dict[str, Any]]] = []
        self.recorded_sessions: list[Any] = []

    def _check_unique_constraints(self, candidate: dict[str, Any], *, ignore_id: ObjectId | None = None) -> None:
        others = [d for d in self.docs if d["_id"] != ignore_id]
        if self.name == "users":
            for existing in others:
                if existing.get("email") == candidate.get("email"):
                    raise DuplicateKeyError(
                        "E11000 duplicate key error collection: users index: uq_users_email",
                        code=11000,
                        details={"keyPattern": {"email": 1}},
                    )
                if (
                    isinstance(candidate.get("phone"), str)
                    and existing.get("phone") == candidate.get("phone")
                ):
                    raise DuplicateKeyError(
                        "E11000 duplicate key error collection: users index: uq_users_phone_partial",
                        code=11000,
                        details={"keyPattern": {"phone": 1}},
                    )
        elif self.name == "service_provider_profiles":
            for existing in others:
                if existing.get("user_id") == candidate.get("user_id"):
                    raise DuplicateKeyError(
                        "E11000 duplicate key error",
                        code=11000,
                        details={"keyPattern": {"user_id": 1}},
                    )
        elif self.name == "service_categories":
            for existing in others:
                if existing.get("canonical_key") == candidate.get("canonical_key"):
                    raise DuplicateKeyError(
                        "E11000 duplicate key error",
                        code=11000,
                        details={"keyPattern": {"canonical_key": 1}},
                    )
        elif self.name == "bookings":
            active = {"pending_acceptance", "accepted", "in_progress", "completed"}
            for existing in others:
                if existing.get("booking_code") == candidate.get("booking_code"):
                    raise DuplicateKeyError(
                        "E11000 duplicate key error",
                        code=11000,
                        details={"keyPattern": {"booking_code": 1}},
                    )
                if (
                    candidate.get("workflow_type") == "customer_to_provider"
                    and existing.get("workflow_type") == "customer_to_provider"
                    and isinstance(candidate.get("service_request_id"), ObjectId)
                    and existing.get("service_request_id") == candidate.get("service_request_id")
                    and candidate.get("status") in active
                    and existing.get("status") in active
                ):
                    raise DuplicateKeyError(
                        "E11000 duplicate key error",
                        code=11000,
                        details={"keyPattern": {"service_request_id": 1}},
                    )
                if (
                    isinstance(candidate.get("idempotency_key"), str)
                    and existing.get("requester_id") == candidate.get("requester_id")
                    and existing.get("idempotency_key") == candidate.get("idempotency_key")
                ):
                    raise DuplicateKeyError(
                        "E11000 duplicate key error",
                        code=11000,
                        details={"keyPattern": {"requester_id": 1, "idempotency_key": 1}},
                    )

    async def insert_one(self, document: dict[str, Any], *, session: Any = None) -> MagicMock:
        if session is not None:
            self.recorded_sessions.append(session)
        doc = copy.deepcopy(document)
        doc.setdefault("_id", ObjectId())
        self._check_unique_constraints(doc)
        self.docs.append(doc)
        res = MagicMock()
        res.inserted_id = doc["_id"]
        return res

    async def find_one(
        self,
        filter_query: dict[str, Any],
        *,
        projection: dict[str, int] | None = None,
        session: Any = None,
    ) -> dict[str, Any] | None:
        if session is not None:
            self.recorded_sessions.append(session)
        self.recorded_find_projections.append(projection)
        for doc in self.docs:
            if _matches_filter(doc, filter_query):
                return _apply_projection(doc, projection)
        return None

    def find(
        self,
        filter_query: dict[str, Any],
        *,
        projection: dict[str, int] | None = None,
        session: Any = None,
    ) -> _FakeAsyncCursor:
        if session is not None:
            self.recorded_sessions.append(session)
        self.recorded_find_projections.append(projection)
        matched = [_apply_projection(doc, projection) for doc in self.docs if _matches_filter(doc, filter_query)]
        return _FakeAsyncCursor(matched)

    async def find_one_and_update(
        self,
        filter_query: dict[str, Any],
        update_doc: dict[str, Any],
        *,
        projection: dict[str, int] | None = None,
        return_document: Any = ReturnDocument.AFTER,
        session: Any = None,
    ) -> dict[str, Any] | None:
        if session is not None:
            self.recorded_sessions.append(session)
        self.recorded_find_projections.append(projection)
        assert return_document == ReturnDocument.AFTER
        for idx, doc in enumerate(self.docs):
            if _matches_filter(doc, filter_query):
                updated = copy.deepcopy(doc)
                for field, value in update_doc.get("$set", {}).items():
                    _set_nested(updated, field, value)
                for field, item in update_doc.get("$push", {}).items():
                    updated.setdefault(field, []).append(copy.deepcopy(item))
                self._check_unique_constraints(updated, ignore_id=doc["_id"])
                self.docs[idx] = updated
                return _apply_projection(updated, projection)
        return None

    async def aggregate(
        self,
        pipeline: list[dict[str, Any]],
        *,
        session: Any = None,
    ) -> _FakeAsyncCursor:
        if session is not None:
            self.recorded_sessions.append(session)
        self.recorded_pipelines.append(copy.deepcopy(pipeline))
        working = copy.deepcopy(self.docs)
        for stage in pipeline:
            if "$geoNear" in stage:
                cfg = stage["$geoNear"]
                lon1, lat1 = cfg["near"]["coordinates"]
                max_m = cfg["maxDistance"]
                dist_field = cfg["distanceField"]
                geo_q = cfg.get("query", {})
                filtered: list[dict[str, Any]] = []
                for doc in working:
                    if not _matches_filter(doc, geo_q):
                        continue
                    lon2, lat2 = doc["location"]["coordinates"]
                    dist_m = _haversine_meters(lon1, lat1, lon2, lat2)
                    if dist_m <= max_m:
                        doc[dist_field] = dist_m
                        filtered.append(doc)
                filtered.sort(key=lambda d: d[dist_field])
                working = filtered
            elif "$addFields" in stage:
                for doc in working:
                    if "distance_km" in stage["$addFields"]:
                        doc["distance_km"] = doc["distance_meters"] / 1000.0
            elif "$match" in stage:
                working = [d for d in working if _matches_filter(d, stage["$match"])]
            elif "$project" in stage:
                working = [_apply_projection(d, stage["$project"]) for d in working]
            elif "$limit" in stage:
                working = working[: stage["$limit"]]
        return _FakeAsyncCursor(working)


class _FakeAsyncDatabase:
    def __init__(self) -> None:
        self._cols: dict[str, _FakeAsyncCollection] = {}

    def __getitem__(self, name: str) -> _FakeAsyncCollection:
        if name not in self._cols:
            self._cols[name] = _FakeAsyncCollection(name)
        return self._cols[name]


# ---------------------------------------------------------------------------
# UserRepository Tests
# ---------------------------------------------------------------------------


def test_user_repository_crud_security_and_open1_email_uniqueness() -> None:
    db = _FakeAsyncDatabase()
    repo = UserRepository(db)

    async def scenario() -> None:
        created = await repo.create_user(
            UserCreateRecord(
                role="customer",
                full_name="  Aarav   Kumar ",
                email=" Aarav@Example.COM ",
                password_hash="$argon2id$hashed_secret_value",
                phone="+91 9876543210",
                default_location=UserLocation(coordinates=(80.2496, 13.0102), city="Chennai"),
            )
        )
        assert created.email == "aarav@example.com"
        assert created.full_name == "Aarav Kumar"
        assert created.phone == "+919876543210"
        assert created.profile_completed is True
        assert "password_hash" not in created.model_dump()

        # Find by ID & normalized email (explicit password_hash: 0 projection enforced)
        by_id = await repo.find_by_id(created.id)
        by_email = await repo.find_by_email("  AARAV@example.com ")
        assert by_id is not None and by_id.id == created.id
        assert by_email is not None and by_email.id == created.id
        assert await repo.email_exists("  aarav@Example.COM ") is True
        assert await repo.email_exists("other@example.com") is False
        assert db["users"].recorded_find_projections[0] == {"password_hash": 0, "password": 0}

        # Update permitted fields & reject missing / invalid IDs
        updated = await repo.update_user(
            created.id,
            UserUpdateRequest(full_name="Aarav R Kumar", phone="+919988776655"),
        )
        assert updated is not None
        assert updated.full_name == "Aarav R Kumar"
        assert updated.phone == "+919988776655"
        assert "password_hash" not in updated.model_dump()

        assert await repo.find_by_id(str(ObjectId())) is None
        assert await repo.find_by_email("missing@example.com") is None
        assert await repo.update_user(str(ObjectId()), UserUpdateRequest(full_name="Nobody")) is None

        # Duplicate email rejected cleanly
        with pytest.raises(DuplicateKeyRepositoryError) as dup_exc:
            await repo.create_user(
                UserCreateRecord(
                    role="provider",
                    full_name="Duplicate Email",
                    email="aarav@example.com",
                    password_hash="$argon2id$other",
                )
            )
        assert dup_exc.value.collection_name == "users"
        assert dup_exc.value.duplicate_fields == ("email",)

        # OPEN-1: soft-deleted user's email remains reserved & excluded from normal finders
        db["users"].docs[0]["account_status"] = "deleted"
        assert await repo.find_by_id(created.id) is None
        assert await repo.find_by_email("aarav@example.com") is None
        assert await repo.email_exists("aarav@example.com") is True

        # Even if DB layer ignores projection and returns password_hash, UserRepository strips it
        active = await repo.create_user(
            UserCreateRecord(
                role="provider",
                full_name="Surya Electricals",
                email="surya@example.com",
                password_hash="$argon2id$never_expose",
            )
        )
        assert active.profile_completed is False
        leaky_col = MagicMock()
        leaky_doc = {**db["users"].docs[1]}
        leaky_col.find_one = AsyncMock(return_value=leaky_doc)
        leaky_db = MagicMock()
        leaky_db.__getitem__ = MagicMock(return_value=leaky_col)
        leaky_repo = UserRepository(leaky_db)
        sanitized = await leaky_repo.find_by_id(active.id)
        assert sanitized is not None
        assert not hasattr(sanitized, "password_hash")
        assert "password_hash" not in sanitized.model_dump()

        with pytest.raises(InvalidIdentifierError):
            await repo.find_by_id("not-a-valid-objectid")

    asyncio.run(scenario())


# ---------------------------------------------------------------------------
# ServiceCategoryRepository Tests
# ---------------------------------------------------------------------------


def test_service_category_repository_crud_filters_and_duplicates() -> None:
    db = _FakeAsyncDatabase()
    repo = ServiceCategoryRepository(db)

    async def scenario() -> None:
        elec = await repo.create_category(
            ServiceCategoryCreateRequest(
                canonical_key="electrician",
                display_name="Electrician",
                worker_type="service_provider",
                description="Electrical wiring, MCB faults, fans, lighting, and sockets.",
                supported_workflows=["customer_to_provider"],
                model1_label="Electrician",
                model3_task_skill=None,
                model4_category="Electrician",
                model4_supported_workflows=["customer_to_provider"],
                is_active=True,
            )
        )
        clean_svc = await repo.create_category(
            ServiceCategoryCreateRequest(
                canonical_key="cleaning_service",
                display_name="Cleaning Service",
                worker_type="service_provider",
                description="Deep residential and commercial sanitization and cleaning.",
                supported_workflows=["customer_to_provider"],
                model1_label="Cleaning",
                model3_task_skill=None,
                model4_category="Cleaning Service",
                model4_supported_workflows=["customer_to_provider"],
                is_active=False,
            )
        )
        helper_clean = await repo.create_category(
            ServiceCategoryCreateRequest(
                canonical_key="cleaning_assistance",
                display_name="Cleaning Assistance",
                worker_type="helper",
                description="General helper assistance for mopping and cleanup.",
                supported_workflows=["customer_to_helper", "provider_to_helper"],
                model1_label="Helper",
                model3_task_skill="Cleaning Assistance",
                model4_category="Cleaning Assistance",
                model4_supported_workflows=["customer_to_helper", "provider_to_helper"],
                is_active=True,
            )
        )

        found_key = await repo.find_by_canonical_key("  electrician ")
        assert found_key is not None and found_key.id == elec.id
        assert await repo.find_by_canonical_key("cleaning_service", active_only=True) is None
        assert (await repo.find_by_id(clean_svc.id)) is not None
        assert await repo.find_by_id(str(ObjectId())) is None

        active_providers = await repo.list_active_by_worker_type("service_provider")
        assert [c.canonical_key for c in active_providers] == ["electrician"]

        active_helpers = await repo.list_active_by_worker_type(
            "helper", workflow_type="provider_to_helper"
        )
        assert [c.canonical_key for c in active_helpers] == [helper_clean.canonical_key]

        updated = await repo.update_category(
            "cleaning_service",
            ServiceCategoryUpdateRequest(is_active=True),
        )
        assert updated is not None and updated.is_active is True
        all_active_providers = await repo.list_active_by_worker_type("service_provider")
        assert [c.canonical_key for c in all_active_providers] == ["cleaning_service", "electrician"]

        with pytest.raises(DuplicateKeyRepositoryError):
            await repo.create_category(
                ServiceCategoryCreateRequest(
                    canonical_key="electrician",
                    display_name="Electrician",
                    worker_type="service_provider",
                    description="Duplicate canonical key entry.",
                    supported_workflows=["customer_to_provider"],
                    model1_label="Electrician",
                    model4_category="Electrician",
                    model4_supported_workflows=["customer_to_provider"],
                )
            )

        with pytest.raises(InvalidIdentifierError):
            await repo.find_by_id("bad-id")

    asyncio.run(scenario())


# ---------------------------------------------------------------------------
# ServiceRequestRepository Tests
# ---------------------------------------------------------------------------


def test_service_request_repository_crud_sorting_and_conditional_status() -> None:
    db = _FakeAsyncDatabase()
    repo = ServiceRequestRepository(db)
    cust_id = ObjectId()
    now = datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)

    def _address() -> ServiceRequestAddress:
        return ServiceRequestAddress(
            city="Chennai",
            locality="Guindy",
            postal_code="600032",
            street_line="14 Sample Road",
            location_zone="Urban",
        )

    async def scenario() -> None:
        r1 = await repo.create_service_request(
            cust_id,
            ServiceRequestCreateRequest(
                workflow_type="customer_to_provider",
                request_text="Bathroom deep cleaning needed",
                task_complexity="Medium",
                expected_duration_hours=3.0,
                urgency="Normal",
                material_required=True,
                location=GeoJsonPoint(coordinates=(80.25, 13.01)),
                address=_address(),
                scheduled_start=now + timedelta(days=1),
            ),
            status="draft",
        )
        assert r1.scheduled_end == r1.scheduled_start + timedelta(hours=3.0)

        r2 = await repo.create_service_request(
            cust_id,
            ServiceRequestCreateRequest(
                workflow_type="customer_to_provider",
                canonical_category_key="electrician",
                task_complexity="High",
                expected_duration_hours=2.0,
                urgency="Urgent",
                material_required=True,
                location=GeoJsonPoint(coordinates=(80.25, 13.01)),
                address=_address(),
                scheduled_start=now + timedelta(days=2),
            ),
            status="open",
        )
        # Ensure distinct created_at for deterministic newest-first sorting
        db["service_requests"].docs[0]["created_at"] = now
        db["service_requests"].docs[1]["created_at"] = now + timedelta(minutes=5)

        listed = await repo.list_by_requester(cust_id)
        assert [item.id for item in listed] == [r2.id, r1.id]
        only_open = await repo.list_by_requester(cust_id, status="open")
        assert [item.id for item in only_open] == [r2.id]

        # Permitted field update syncs canonical_category_key & selected_service_category
        updated_fields = await repo.update_fields(
            r1.id,
            ServiceRequestUpdateRequest(canonical_category_key="cleaning_service"),
            allowed_statuses=("draft", "needs_clarification"),
        )
        assert updated_fields is not None
        assert updated_fields.canonical_category_key == "cleaning_service"
        assert updated_fields.selected_service_category == "Cleaning Service"

        # Conditional status transition succeeds when source status matches
        ml_snap = ServiceRequestMLClassification(
            predicted_category="Cleaning",
            confidence=0.95,
            probabilities={"Cleaning": 0.95, "Helper": 0.05},
            status="classified",
            needs_clarification=False,
            model_version="1.0.0",
            classified_at=now,
        )
        opened = await repo.update_status(
            r1.id,
            expected_statuses=("draft",),
            new_status="open",
            ml_classification=ml_snap,
        )
        assert opened is not None and opened.status == "open"

        # Conditional transition fails cleanly (returns None) when prior status mismatch
        missed = await repo.update_status(
            r1.id,
            expected_statuses=("draft",),
            new_status="provider_selected",
        )
        assert missed is None

        booking_oid = ObjectId()
        booked = await repo.update_status(
            r1.id,
            expected_statuses=("open",),
            new_status="booked",
            selected_booking_id=booking_oid,
        )
        assert booked is not None and booked.selected_booking_id == str(booking_oid)

        assert await repo.find_by_id(str(ObjectId())) is None
        with pytest.raises(InvalidIdentifierError):
            await repo.find_by_id("invalid-oid")

    asyncio.run(scenario())


# ---------------------------------------------------------------------------
# ServiceProviderProfileRepository Tests
# ---------------------------------------------------------------------------


def test_provider_profile_repository_queries_and_geo_discovery() -> None:
    db = _FakeAsyncDatabase()
    repo = ServiceProviderProfileRepository(db)

    async def scenario() -> None:
        # Provider 1: nearby (~2 km), verified, available, 10 km radius, remaining capacity (0 < 2)
        p1_user = ObjectId()
        p1 = await repo.create_profile(
            p1_user,
            ServiceProviderProfileCreateRequest(
                primary_category_key="electrician",
                category_keys=["electrician"],
                skills=["MCB repair", "Wiring"],
                experience_years=6.0,
                location=GeoJsonPoint(coordinates=(80.26, 13.02)),
                city="Chennai",
                locality="Saidapet",
                location_zone="Urban",
                service_radius_km=10.0,
                is_available=True,
                max_active_workload=2,
            ),
            verification_status="verified",
        )

        # Provider 2: ~4 km away, BUT service_radius_km=2.0 -> excluded by bidirectional radius check!
        p2_user = ObjectId()
        await repo.create_profile(
            p2_user,
            ServiceProviderProfileCreateRequest(
                primary_category_key="electrician",
                category_keys=["electrician"],
                skills=["Panel work"],
                experience_years=3.0,
                location=GeoJsonPoint(coordinates=(80.28, 13.04)),
                city="Chennai",
                locality="T. Nagar",
                location_zone="Urban",
                service_radius_km=2.0,
                is_available=True,
                max_active_workload=2,
            ),
            verification_status="verified",
        )

        # Provider 3: nearby, available, BUT at full workload (current_workload == max_active_workload)
        p3_user = ObjectId()
        await repo.create_profile(
            p3_user,
            ServiceProviderProfileCreateRequest(
                primary_category_key="electrician",
                category_keys=["electrician"],
                skills=["Switchboards"],
                experience_years=4.0,
                location=GeoJsonPoint(coordinates=(80.251, 13.011)),
                city="Chennai",
                locality="Guindy",
                location_zone="Urban",
                service_radius_km=15.0,
                is_available=True,
                max_active_workload=1,
            ),
            verification_status="verified",
        )
        db["service_provider_profiles"].docs[2]["current_workload"] = 1

        # Duplicate user_id profile rejected
        with pytest.raises(DuplicateKeyRepositoryError) as dup_exc:
            await repo.create_profile(
                p1_user,
                ServiceProviderProfileCreateRequest(
                    primary_category_key="plumber",
                    category_keys=["plumber"],
                    skills=["Pipe fitting"],
                    experience_years=2.0,
                    location=GeoJsonPoint(coordinates=(80.26, 13.02)),
                    city="Chennai",
                    location_zone="Urban",
                    max_active_workload=2,
                ),
            )
        assert dup_exc.value.duplicate_fields == ("user_id",)

        found = await repo.find_by_user_id(p1_user)
        assert found is not None and found.id == p1.id
        assert await repo.find_by_user_id(str(ObjectId())) is None

        # Non-geo query respects category, availability, verification, and remaining capacity
        all_avail = await repo.find_by_category_and_availability("electrician", is_available=True)
        assert len(all_avail) == 3
        with_cap = await repo.find_by_category_and_availability(
            "electrician", is_available=True, with_remaining_capacity=True
        )
        assert len(with_cap) == 2

        # Location-based $geoNear query enforces bidirectional service_radius_km + workload + privacy
        nearby = await repo.find_nearby_available_providers(
            category_key="electrician",
            longitude=80.25,
            latitude=13.01,
            max_distance_km=25.0,
        )
        assert len(nearby) == 1
        assert isinstance(nearby[0], NearbyProviderCandidate)
        assert nearby[0].user_id == str(p1_user)
        assert nearby[0].city == "Chennai"
        assert nearby[0].locality == "Saidapet"
        assert nearby[0].distance_km < 10.0
        assert not hasattr(nearby[0], "location")

        # Verify emitted $geoNear pipeline matches Section 6 structure
        emitted_pipeline = db["service_provider_profiles"].recorded_pipelines[-1]
        assert "$geoNear" in emitted_pipeline[0]
        assert emitted_pipeline[0]["$geoNear"]["near"] == {
            "type": "Point",
            "coordinates": [80.25, 13.01],
        }
        assert {"$project": {"location": 0}} in emitted_pipeline

        # Reject swapped [lat, lon] geo input before querying
        with pytest.raises(ValueError):
            await repo.find_nearby_available_providers(
                category_key="electrician",
                longitude=13.01,
                latitude=95.0,
            )

        updated = await repo.update_profile_by_user_id(
            p1_user,
            ServiceProviderProfileUpdateRequest(is_available=False, service_radius_km=18.0),
        )
        assert updated is not None and updated.is_available is False

        with pytest.raises(InvalidIdentifierError):
            await repo.find_by_user_id("invalid-user-id")

    asyncio.run(scenario())


# ---------------------------------------------------------------------------
# BookingRepository Tests
# ---------------------------------------------------------------------------


def test_booking_repository_crud_conditional_updates_overlap_and_errors() -> None:
    db = _FakeAsyncDatabase()
    repo = BookingRepository(db)
    cust_id = ObjectId()
    worker_id = ObjectId()
    profile_id = ObjectId()
    sr_id = ObjectId()
    start = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)
    end = start + timedelta(hours=2)

    async def scenario() -> None:
        created = await repo.create_booking(
            BookingCreateRecord(
                booking_code="BK-20261205-0001",
                workflow_type="customer_to_provider",
                service_request_id=str(sr_id),
                requester_id=str(cust_id),
                requester_role="customer",
                worker_id=str(worker_id),
                worker_role="provider",
                worker_profile_id=str(profile_id),
                canonical_category_key="electrician",
                scheduled_start=start,
                scheduled_end=end,
                expected_duration_hours=2.0,
                service_location=BookingServiceLocation(
                    location=GeoJsonPoint(coordinates=(80.25, 13.01)),
                    city="Chennai",
                    locality="Guindy",
                    location_zone="Urban",
                    address_unlocked=False,
                ),
                status="pending_acceptance",
                changed_by=str(cust_id),
                initial_reason="Booking requested",
                idempotency_key="idem-c2p-001",
            )
        )
        assert created.status == "pending_acceptance"
        assert created.service_location.address_unlocked is False
        assert len(created.status_history) == 1

        assert (await repo.find_by_id(created.id)) is not None
        assert (await repo.find_by_booking_code("BK-20261205-0001")) is not None
        assert (await repo.find_by_idempotency_key(cust_id, "idem-c2p-001")) is not None
        assert await repo.find_by_id(str(ObjectId())) is None

        # Duplicate active service_request_id or idempotency_key triggers DuplicateKeyRepositoryError
        with pytest.raises(DuplicateKeyRepositoryError):
            await repo.create_booking(
                BookingCreateRecord(
                    booking_code="BK-20261205-0002",
                    workflow_type="customer_to_provider",
                    service_request_id=str(sr_id),
                    requester_id=str(cust_id),
                    requester_role="customer",
                    worker_id=str(ObjectId()),
                    worker_role="provider",
                    worker_profile_id=str(ObjectId()),
                    canonical_category_key="electrician",
                    scheduled_start=start + timedelta(hours=3),
                    scheduled_end=end + timedelta(hours=3),
                    expected_duration_hours=2.0,
                    service_location=BookingServiceLocation(
                        location=GeoJsonPoint(coordinates=(80.25, 13.01)),
                        city="Chennai",
                        location_zone="Urban",
                        address_unlocked=False,
                    ),
                    changed_by=str(cust_id),
                )
            )

        # Conditional update fails if wrong actor or wrong prior status
        assert (
            await repo.update_status_conditionally(
                created.id,
                expected_statuses=("pending_acceptance",),
                new_status="accepted",
                changed_by=cust_id,
                worker_id=ObjectId(),  # wrong worker
                address_unlocked=True,
            )
            is None
        )

        # Worker accepts atomically, unlocking address & recording response time
        accepted_at = start - timedelta(hours=12)
        accepted = await repo.update_status_conditionally(
            created.id,
            expected_statuses=("pending_acceptance",),
            new_status="accepted",
            changed_by=worker_id,
            worker_id=worker_id,
            reason="Provider accepted",
            responded_at=accepted_at,
            address_unlocked=True,
            agreed_price_inr=750.0,
        )
        assert accepted is not None
        assert accepted.status == "accepted"
        assert accepted.service_location.address_unlocked is True
        assert accepted.agreed_price_inr == 750.0
        assert len(accepted.status_history) == 2

        # Overlap check detects accepted booking in overlapping window & ignores non-overlapping window
        assert (
            await repo.has_overlapping_active_booking(
                worker_id,
                scheduled_start=start + timedelta(minutes=30),
                scheduled_end=end + timedelta(minutes=30),
            )
            is True
        )
        assert (
            await repo.has_overlapping_active_booking(
                worker_id,
                scheduled_start=end,
                scheduled_end=end + timedelta(hours=2),
            )
            is False
        )
        assert (
            await repo.has_overlapping_active_booking(
                worker_id,
                scheduled_start=start,
                scheduled_end=end,
                exclude_booking_id=created.id,
            )
            is False
        )

        # Create a second booking for list sorting tests (completed later start time vs accepted earlier)
        b2 = await repo.create_booking(
            BookingCreateRecord(
                booking_code="BK-20261205-0003",
                workflow_type="customer_to_provider",
                service_request_id=str(ObjectId()),
                requester_id=str(cust_id),
                requester_role="customer",
                worker_id=str(worker_id),
                worker_role="provider",
                worker_profile_id=str(profile_id),
                canonical_category_key="electrician",
                scheduled_start=start - timedelta(days=1),
                scheduled_end=end - timedelta(days=1),
                expected_duration_hours=2.0,
                service_location=BookingServiceLocation(
                    location=GeoJsonPoint(coordinates=(80.25, 13.01)),
                    city="Chennai",
                    location_zone="Urban",
                    address_unlocked=False,
                ),
                status="pending_acceptance",
                changed_by=str(cust_id),
            )
        )
        db["bookings"].docs[0]["created_at"] = start - timedelta(days=3)
        db["bookings"].docs[1]["created_at"] = start - timedelta(days=2)

        by_req = await repo.list_by_requester(cust_id)
        assert [b.id for b in by_req] == [b2.id, created.id]

        by_worker = await repo.list_by_worker(worker_id)
        assert [b.id for b in by_worker] == [b2.id, created.id]  # scheduled_start ASC

        # Forward session argument is passed cleanly into PyMongo calls
        mock_session = object()
        await repo.find_by_id(created.id, session=mock_session)
        assert mock_session in db["bookings"].recorded_sessions

        with pytest.raises(InvalidIdentifierError):
            await repo.find_by_id("not-an-oid")

    asyncio.run(scenario())


def test_unexpected_mongo_errors_and_package_exports() -> None:
    failing_col = MagicMock()
    failing_col.find_one = AsyncMock(side_effect=OperationFailure("server topology failure", code=91))
    failing_db = MagicMock()
    failing_db.__getitem__ = MagicMock(return_value=failing_col)

    user_repo = UserRepository(failing_db)
    with pytest.raises(DatabaseOperationError) as err_info:
        asyncio.run(user_repo.find_by_id(str(ObjectId())))
    assert err_info.value.collection_name == "users"
    assert err_info.value.operation == "find_one"

    with pytest.raises(RepositoryError):
        UserRepository(None)

    for symbol in (
        "BaseRepository",
        "BookingCreateRecord",
        "BookingRepository",
        "DatabaseOperationError",
        "DuplicateKeyRepositoryError",
        "InvalidIdentifierError",
        "NearbyProviderCandidate",
        "RepositoryError",
        "ServiceCategoryRepository",
        "ServiceProviderProfileRepository",
        "ServiceRequestRepository",
        "UserCreateRecord",
        "UserRepository",
        "to_object_id",
    ):
        assert symbol in repos_pkg.__all__
        assert hasattr(repos_pkg, symbol)
