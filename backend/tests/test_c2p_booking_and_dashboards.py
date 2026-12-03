"""Isolated API tests for Customer/Provider dashboards, C2P Booking lifecycle, Notifications, and Reviews."""

from __future__ import annotations

import copy
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.results import InsertOneResult

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings
from backend.app.core.security import create_access_token, hash_password
from backend.app.db.connection import MongoDatabaseManager
from backend.app.main import create_app

_TEST_JWT_SECRET = "test-jwt-secret-key-at-least-32-chars!"


class _InMemoryMarketCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = list(docs)

    def sort(self, sort_spec: list[tuple[str, int]]) -> "_InMemoryMarketCursor":
        for field, direction in reversed(sort_spec):
            self._docs.sort(key=lambda doc: doc.get(field, ""), reverse=(direction < 0))
        return self

    def skip(self, count: int) -> "_InMemoryMarketCursor":
        self._docs = self._docs[count:]
        return self

    def limit(self, count: int) -> "_InMemoryMarketCursor":
        self._docs = self._docs[:count]
        return self

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        if length is not None:
            return copy.deepcopy(self._docs[:length])
        return copy.deepcopy(self._docs)


class _InMemoryMarketCollection:
    def __init__(self, name: str) -> None:
        self.name = name
        self.docs: list[dict[str, Any]] = []

    @staticmethod
    def _matches(doc: dict[str, Any], query: dict[str, Any]) -> bool:
        for key, expected in query.items():
            if key == "$expr":
                # Support {"$lt": ["$current_workload", "$max_active_workload"]}
                if "$lt" in expected:
                    a, b = expected["$lt"]
                    va = doc.get(a.lstrip("$")) if isinstance(a, str) and a.startswith("$") else a
                    vb = doc.get(b.lstrip("$")) if isinstance(b, str) and b.startswith("$") else b
                    if not (va < vb):
                        return False
                continue

            val = doc.get(key)
            if isinstance(expected, dict):
                if "$ne" in expected and val == expected["$ne"]:
                    return False
                if "$in" in expected and val not in expected["$in"]:
                    return False
                if "$lt" in expected and not (val < expected["$lt"]):
                    return False
                if "$gt" in expected and not (val > expected["$gt"]):
                    return False
            elif val != expected:
                return False
        return True

    @staticmethod
    def _project(doc: dict[str, Any], projection: dict[str, int] | None) -> dict[str, Any]:
        copied = copy.deepcopy(doc)
        if not projection:
            return copied
        excluded = {k for k, v in projection.items() if v == 0}
        if excluded:
            return {k: v for k, v in copied.items() if k not in excluded}
        included = {k for k, v in projection.items() if v == 1}
        res = {k: copied[k] for k in included if k in copied}
        if projection.get("_id", 1) != 0:
            res["_id"] = copied["_id"]
        return res

    @staticmethod
    def _apply_update(doc: dict[str, Any], update: dict[str, Any]) -> None:
        if "$set" in update:
            for key, val in copy.deepcopy(update["$set"]).items():
                if "." in key:
                    parent, child = key.split(".", 1)
                    doc.setdefault(parent, {})[child] = val
                else:
                    doc[key] = val
        if "$inc" in update:
            for key, delta in update["$inc"].items():
                doc[key] = doc.get(key, 0) + delta
        if "$push" in update:
            for key, entry in copy.deepcopy(update["$push"]).items():
                doc.setdefault(key, []).append(entry)

    async def insert_one(self, doc: dict[str, Any]) -> InsertOneResult:
        copied = copy.deepcopy(doc)
        oid = copied.setdefault("_id", ObjectId())
        self.docs.append(copied)
        return InsertOneResult(inserted_id=oid, acknowledged=True)

    async def find_one(
        self,
        query: dict[str, Any],
        *,
        projection: dict[str, int] | None = None,
    ) -> dict[str, Any] | None:
        for existing in self.docs:
            if self._matches(existing, query):
                return self._project(existing, projection)
        return None

    def find(
        self,
        query: dict[str, Any],
        *,
        projection: dict[str, int] | None = None,
    ) -> _InMemoryMarketCursor:
        matched = [
            self._project(existing, projection)
            for existing in self.docs
            if self._matches(existing, query)
        ]
        return _InMemoryMarketCursor(matched)

    async def find_one_and_update(
        self,
        query: dict[str, Any],
        update: dict[str, Any],
        *,
        return_document: Any = None,
        projection: dict[str, int] | None = None,
    ) -> dict[str, Any] | None:
        del return_document
        for existing in self.docs:
            if self._matches(existing, query):
                self._apply_update(existing, update)
                return self._project(existing, projection)
        return None


class _InMemoryMarketDatabase:
    def __init__(self) -> None:
        self._cols: dict[str, _InMemoryMarketCollection] = {}

    def __getitem__(self, name: str) -> _InMemoryMarketCollection:
        if name not in self._cols:
            self._cols[name] = _InMemoryMarketCollection(name)
        return self._cols[name]


def _seed_marketplace_db() -> tuple[_InMemoryMarketDatabase, dict[str, ObjectId]]:
    db = _InMemoryMarketDatabase()
    now = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
    ids = {
        "customer_id": ObjectId("67502a000000000000000101"),
        "provider_id": ObjectId("67502a000000000000000102"),
        "other_provider_id": ObjectId("67502a000000000000000104"),
        "provider_profile_id": ObjectId("67502b000000000000000201"),
        "other_provider_profile_id": ObjectId("67502b000000000000000203"),
        "request_id": ObjectId("67502e000000000000000501"),
    }

    db["service_categories"].docs.extend(
        [
            {
                "_id": ObjectId("67502d000000000000000401"),
                "canonical_key": "electrician",
                "display_name": "Electrician",
                "worker_type": "service_provider",
                "description": "Electrical wiring & MCB repairs",
                "supported_workflows": ["customer_to_provider"],
                "model1_label": "Electrician",
                "model3_task_skill": None,
                "model4_category": "Electrician",
                "model4_supported_workflows": ["customer_to_provider"],
                "esco_reference": None,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
        ]
    )

    pw_hash = hash_password("DemoPass123")
    for uid, role, name, email in (
        (ids["customer_id"], "customer", "Ananya Krishnan", "ananya@demo.invalid"),
        (ids["provider_id"], "provider", "Karthik Subramanian", "karthik@demo.invalid"),
        (ids["other_provider_id"], "provider", "Arun Kumar", "arun@demo.invalid"),
    ):
        db["users"].docs.append(
            {
                "_id": uid,
                "role": role,
                "full_name": name,
                "email": email,
                "phone": None,
                "password_hash": pw_hash,
                "email_verified": True,
                "phone_verified": True,
                "account_status": "active",
                "default_location": None,
                "profile_completed": True,
                "last_login_at": None,
                "deleted_at": None,
                "created_at": now,
                "updated_at": now,
            }
        )

    db["service_provider_profiles"].docs.extend(
        [
            {
                "_id": ids["provider_profile_id"],
                "user_id": ids["provider_id"],
                "primary_category_key": "electrician",
                "category_keys": ["electrician"],
                "skills": ["MCB repair", "Wiring"],
                "bio": "Master electrician in Adyar",
                "experience_years": 6.0,
                "location": {"type": "Point", "coordinates": [80.2565, 13.0067]},
                "city": "Chennai",
                "locality": "Adyar",
                "location_zone": "Urban",
                "service_radius_km": 15.0,
                "verification_status": "verified",
                "is_available": True,
                "weekly_schedule": [],
                "current_workload": 0,
                "max_active_workload": 2,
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
            },
            {
                "_id": ids["other_provider_profile_id"],
                "user_id": ids["other_provider_id"],
                "primary_category_key": "electrician",
                "category_keys": ["electrician"],
                "skills": ["Wiring"],
                "bio": "Velachery electrician",
                "experience_years": 4.0,
                "location": {"type": "Point", "coordinates": [80.2209, 12.9784]},
                "city": "Chennai",
                "locality": "Velachery",
                "location_zone": "Urban",
                "service_radius_km": 15.0,
                "verification_status": "verified",
                "is_available": True,
                "weekly_schedule": [],
                "current_workload": 0,
                "max_active_workload": 2,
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
            },
        ]
    )

    start = now + timedelta(days=1)
    end = start + timedelta(hours=2)
    db["service_requests"].docs.append(
        {
            "_id": ids["request_id"],
            "requester_id": ids["customer_id"],
            "workflow_type": "customer_to_provider",
            "request_text": "My ceiling fan is not working.",
            "ml_classification": {
                "predicted_category": "Electrician",
                "confidence": 0.89,
                "probabilities": {"Electrician": 0.89},
                "status": "classified",
                "needs_clarification": False,
                "secondary_categories": [],
                "clarification_reason": None,
                "model_version": "1.0.0",
                "classified_at": now,
            },
            "canonical_category_key": "electrician",
            "selected_service_category": "Electrician",
            "task_complexity": "Medium",
            "expected_duration_hours": 2.0,
            "number_of_workers": 1,
            "urgency": "Urgent",
            "material_required": True,
            "location": {"type": "Point", "coordinates": [80.2496, 13.0102]},
            "address": {
                "city": "Chennai",
                "locality": "Guindy",
                "postal_code": "600032",
                "street_line": "14 Secret Residential Cross Street",
                "location_zone": "Urban",
            },
            "scheduled_start": start,
            "scheduled_end": end,
            "status": "open",
            "price_range_estimate": None,
            "selected_booking_id": None,
            "linked_helper_requirement_id": None,
            "is_deleted": False,
            "created_at": now,
            "updated_at": now,
        }
    )
    return db, ids


def _make_app(db: _InMemoryMarketDatabase) -> Any:
    client = MagicMock()
    client.admin = MagicMock()
    client.admin.command = AsyncMock(return_value={"ok": 1.0})
    client.close = AsyncMock(return_value=None)
    client.__getitem__ = MagicMock(return_value=db)
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: client,
    )
    return create_app(
        settings=Settings(
            app_env="development",
            mongodb_database="hyperlocal_workforce",
            jwt_secret_key=_TEST_JWT_SECRET,
        ),
        db_manager=manager,
    )


def _headers(uid: ObjectId, role: str) -> dict[str, str]:
    token = create_access_token(user_id=str(uid), role=role, secret_key=_TEST_JWT_SECRET)
    return {"Authorization": f"Bearer {token}"}


def test_complete_c2p_booking_lifecycle_notifications_and_review() -> None:
    db, ids = _seed_marketplace_db()
    app = _make_app(db)
    cust_headers = _headers(ids["customer_id"], "customer")
    prov_headers = _headers(ids["provider_id"], "provider")
    other_prov_headers = _headers(ids["other_provider_id"], "provider")

    with TestClient(app) as client:
        # 1. Customer & Provider role isolation checks
        assert client.get("/api/v1/providers/me/summary", headers=cust_headers).status_code == 403
        assert client.get("/api/v1/customers/me/summary", headers=prov_headers).status_code == 403

        # 2. Initial customer summary reflects real seeded request and 0 bookings
        cust_sum = client.get("/api/v1/customers/me/summary", headers=cust_headers)
        assert cust_sum.status_code == 200
        assert cust_sum.json() == {
            "total_requests": 1,
            "pending_requests": 1,
            "active_bookings": 0,
            "completed_services": 0,
        }

        # 3. Customer selects provider with idempotency key -> 201 pending_acceptance
        create_payload = {
            "service_request_id": str(ids["request_id"]),
            "worker_id": str(ids["provider_id"]),
            "worker_profile_id": str(ids["provider_profile_id"]),
            "idempotency_key": "select-elec-1",
        }
        bk_res = client.post("/api/v1/bookings", json=create_payload, headers=cust_headers)
        assert bk_res.status_code == 201
        booking = bk_res.json()
        booking_id = booking["id"]
        assert booking["status"] == "pending_acceptance"
        assert booking["service_location"]["address_unlocked"] is False

        # Idempotent retry returns same booking ID without duplicating
        retry_res = client.post("/api/v1/bookings", json=create_payload, headers=cust_headers)
        assert retry_res.status_code == 201
        assert retry_res.json()["id"] == booking_id

        # Duplicate active booking for same open/selected request with new key -> 409
        dup_res = client.post(
            "/api/v1/bookings",
            json={**create_payload, "idempotency_key": "select-elec-2"},
            headers=cust_headers,
        )
        assert dup_res.status_code == 409

        # 4. Before acceptance, street address is hidden from provider
        prov_bookings = client.get("/api/v1/bookings", headers=prov_headers)
        assert prov_bookings.status_code == 200
        assert prov_bookings.json()[0]["street_line"] is None

        # Provider received booking_created notification
        prov_notifs = client.get("/api/v1/notifications", headers=prov_headers)
        assert prov_notifs.status_code == 200
        assert len(prov_notifs.json()) == 1
        assert prov_notifs.json()[0]["notification_type"] == "booking_created"

        # Unrelated provider cannot accept -> 403
        assert (
            client.post(f"/api/v1/bookings/{booking_id}/accept", headers=other_prov_headers).status_code
            == 403
        )
        # Forward-only check: cannot complete before accept/start -> 409
        assert (
            client.post(f"/api/v1/bookings/{booking_id}/complete", headers=prov_headers).status_code
            == 409
        )

        # 5. Provider accepts -> workload=1, address unlocked, request="booked"
        acc_res = client.post(f"/api/v1/bookings/{booking_id}/accept", headers=prov_headers)
        assert acc_res.status_code == 200
        assert acc_res.json()["status"] == "accepted"
        assert acc_res.json()["service_location"]["address_unlocked"] is True

        prov_bookings_after = client.get("/api/v1/bookings", headers=prov_headers)
        assert prov_bookings_after.json()[0]["street_line"] == "14 Secret Residential Cross Street"

        prov_sum = client.get("/api/v1/providers/me/summary", headers=prov_headers)
        assert prov_sum.json()["current_workload"] == 1
        assert prov_sum.json()["remaining_capacity"] == 1
        assert prov_sum.json()["active_jobs_count"] == 1

        # Customer cannot review before completion -> 409
        early_rev = client.post(
            "/api/v1/reviews",
            json={"booking_id": booking_id, "rating": 5, "comment": "Too early"},
            headers=cust_headers,
        )
        assert early_rev.status_code == 409

        # 6. Provider starts & completes -> workload back to 0, completed_jobs_count=1
        start_res = client.post(f"/api/v1/bookings/{booking_id}/start", headers=prov_headers)
        assert start_res.status_code == 200
        assert start_res.json()["status"] == "in_progress"

        comp_res = client.post(f"/api/v1/bookings/{booking_id}/complete", headers=prov_headers)
        assert comp_res.status_code == 200
        assert comp_res.json()["status"] == "completed"
        assert comp_res.json()["completed_at"] is not None

        final_prov_sum = client.get("/api/v1/providers/me/summary", headers=prov_headers).json()
        assert final_prov_sum["current_workload"] == 0
        assert final_prov_sum["completed_jobs_count"] == 1

        # 7. Customer submits genuine review -> updates aggregate rating, blocks duplicate
        rev_res = client.post(
            "/api/v1/reviews",
            json={
                "booking_id": booking_id,
                "rating": 5,
                "comment": "Prompt and clean fan repair.",
                "tags": ["punctual", "clean_work"],
            },
            headers=cust_headers,
        )
        assert rev_res.status_code == 201
        assert rev_res.json()["rating"] == 5

        dup_rev = client.post(
            "/api/v1/reviews",
            json={"booking_id": booking_id, "rating": 4},
            headers=cust_headers,
        )
        assert dup_rev.status_code == 409

        rated_sum = client.get("/api/v1/providers/me/summary", headers=prov_headers).json()
        assert rated_sum["rating_average"] == 5.0
        assert rated_sum["rating_count"] == 1

        # Customer notifications received accept & completion updates
        cust_notifs = client.get("/api/v1/notifications", headers=cust_headers).json()
        assert len(cust_notifs) >= 2
        notif_id = cust_notifs[0]["id"]
        mark_res = client.patch(f"/api/v1/notifications/{notif_id}/read", headers=cust_headers)
        assert mark_res.status_code == 200
        assert mark_res.json()["is_read"] is True


def test_provider_rejection_restores_open_request_and_profile_edits_protect_system_fields() -> None:
    db, ids = _seed_marketplace_db()
    app = _make_app(db)
    cust_headers = _headers(ids["customer_id"], "customer")
    prov_headers = _headers(ids["provider_id"], "provider")

    with TestClient(app) as client:
        bk_res = client.post(
            "/api/v1/bookings",
            json={
                "service_request_id": str(ids["request_id"]),
                "worker_id": str(ids["provider_id"]),
                "worker_profile_id": str(ids["provider_profile_id"]),
            },
            headers=cust_headers,
        )
        booking_id = bk_res.json()["id"]

        rej_res = client.post(
            f"/api/v1/bookings/{booking_id}/reject",
            json={"reason": "Schedule conflict"},
            headers=prov_headers,
        )
        assert rej_res.status_code == 200
        assert rej_res.json()["status"] == "rejected"

        # Customer request returned to open, so customer can select second electrician
        bk2_res = client.post(
            "/api/v1/bookings",
            json={
                "service_request_id": str(ids["request_id"]),
                "worker_id": str(ids["other_provider_id"]),
                "worker_profile_id": str(ids["other_provider_profile_id"]),
            },
            headers=cust_headers,
        )
        assert bk2_res.status_code == 201

        # Provider availability toggle and safe profile edit
        avail_res = client.patch(
            "/api/v1/providers/me/availability",
            json={"is_available": False},
            headers=prov_headers,
        )
        assert avail_res.status_code == 200
        assert avail_res.json()["is_available"] is False

        # Attempting to modify verification_status rejected with 422 extra="forbid"
        tamper_res = client.patch(
            "/api/v1/providers/me/profile",
            json={"verification_status": "verified"},
            headers=prov_headers,
        )
        assert tamper_res.status_code == 422

        # Customer profile update
        cust_patch = client.patch(
            "/api/v1/customers/me/profile",
            json={"full_name": "Ananya K. Updated"},
            headers=cust_headers,
        )
        assert cust_patch.status_code == 200
        assert cust_patch.json()["full_name"] == "Ananya K. Updated"
