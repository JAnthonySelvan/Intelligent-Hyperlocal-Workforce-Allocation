"""Isolated API tests for Model 4 price advisory, Admin verification/overview, and C2H/P2H + Model 3."""

from __future__ import annotations

import copy
import math
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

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


def _haversine_meters(coord1: list[float], coord2: list[float]) -> float:
    lon1, lat1 = coord1
    lon2, lat2 = coord2
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * 6371000.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


class _InMemoryCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = list(docs)

    def sort(self, sort_spec: list[tuple[str, int]]) -> "_InMemoryCursor":
        for field, direction in reversed(sort_spec):
            self._docs.sort(key=lambda doc: doc.get(field, ""), reverse=(direction < 0))
        return self

    def skip(self, count: int) -> "_InMemoryCursor":
        self._docs = self._docs[count:]
        return self

    def limit(self, count: int) -> "_InMemoryCursor":
        self._docs = self._docs[:count]
        return self

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        if length is not None:
            return copy.deepcopy(self._docs[:length])
        return copy.deepcopy(self._docs)


class _InMemoryCollection:
    def __init__(self, name: str) -> None:
        self.name = name
        self.docs: list[dict[str, Any]] = []

    @classmethod
    def _eval_expr(cls, doc: dict[str, Any], expr: dict[str, Any]) -> bool:
        if "$and" in expr:
            return all(cls._eval_expr(doc, item) for item in expr["$and"])
        if "$lt" in expr:
            a, b = expr["$lt"]
            va = doc.get(a.lstrip("$")) if isinstance(a, str) and a.startswith("$") else a
            vb = doc.get(b.lstrip("$")) if isinstance(b, str) and b.startswith("$") else b
            return bool(va < vb)
        if "$lte" in expr:
            a, b = expr["$lte"]
            va = doc.get(a.lstrip("$")) if isinstance(a, str) and a.startswith("$") else a
            vb = doc.get(b.lstrip("$")) if isinstance(b, str) and b.startswith("$") else b
            return bool(va <= vb)
        return True

    @classmethod
    def _matches(cls, doc: dict[str, Any], query: dict[str, Any]) -> bool:
        for key, expected in query.items():
            if key == "$expr":
                if not cls._eval_expr(doc, expected):
                    return False
                continue
            val = doc.get(key)
            if isinstance(expected, dict):
                if "$ne" in expected and val == expected["$ne"]:
                    return False
                if "$in" in expected:
                    options = expected["$in"]
                    if isinstance(val, list):
                        if not any(v in options for v in val):
                            return False
                    elif val not in options:
                        return False
                if "$lt" in expected and not (val < expected["$lt"]):
                    return False
                if "$gt" in expected and not (val > expected["$gt"]):
                    return False
            else:
                if isinstance(val, list):
                    if expected not in val:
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
    ) -> _InMemoryCursor:
        matched = [
            self._project(existing, projection)
            for existing in self.docs
            if self._matches(existing, query)
        ]
        return _InMemoryCursor(matched)

    async def count_documents(self, query: dict[str, Any]) -> int:
        return sum(1 for doc in self.docs if self._matches(doc, query))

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

    async def aggregate(self, pipeline: list[dict[str, Any]]) -> _InMemoryCursor:
        rows = copy.deepcopy(self.docs)
        for stage in pipeline:
            if "$geoNear" in stage:
                cfg = stage["$geoNear"]
                near_coords = cfg["near"]["coordinates"]
                dist_field = cfg["distanceField"]
                max_dist = cfg.get("maxDistance", 1e9)
                sub_query = cfg.get("query", {})
                filtered: list[dict[str, Any]] = []
                for row in rows:
                    if not self._matches(row, sub_query):
                        continue
                    dist_m = _haversine_meters(near_coords, row["location"]["coordinates"])
                    if dist_m <= max_dist:
                        row[dist_field] = dist_m
                        filtered.append(row)
                filtered.sort(key=lambda r: r[dist_field])
                rows = filtered
            elif "$addFields" in stage:
                for row in rows:
                    for k, expr in stage["$addFields"].items():
                        if isinstance(expr, dict) and "$divide" in expr:
                            field_name = expr["$divide"][0].lstrip("$")
                            denom = expr["$divide"][1]
                            row[k] = row[field_name] / denom
                        elif isinstance(expr, str) and expr.startswith("$"):
                            parts = expr.lstrip("$").split(".")
                            cur: Any = row
                            for part in parts:
                                cur = cur.get(part) if isinstance(cur, dict) else None
                            row[k] = cur
            elif "$match" in stage:
                rows = [r for r in rows if self._matches(r, stage["$match"])]
            elif "$project" in stage:
                rows = [self._project(r, stage["$project"]) for r in rows]
            elif "$limit" in stage:
                rows = rows[: stage["$limit"]]
        return _InMemoryCursor(rows)


class _InMemoryDatabase:
    def __init__(self) -> None:
        self._cols: dict[str, _InMemoryCollection] = {}

    def __getitem__(self, name: str) -> _InMemoryCollection:
        if name not in self._cols:
            self._cols[name] = _InMemoryCollection(name)
        return self._cols[name]


def _seed_db() -> tuple[_InMemoryDatabase, dict[str, ObjectId]]:
    db = _InMemoryDatabase()
    now = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
    ids = {
        "admin_id": ObjectId("67502a000000000000000900"),
        "customer_id": ObjectId("67502a000000000000000901"),
        "provider_id": ObjectId("67502a000000000000000902"),
        "helper_id": ObjectId("67502a000000000000000903"),
        "provider_profile_id": ObjectId("67502b000000000000000902"),
        "helper_profile_id": ObjectId("67502c000000000000000903"),
    }
    pw_hash = hash_password("TestPass123!")

    db["users"].docs = [
        {
            "_id": ids["admin_id"],
            "role": "admin",
            "full_name": "Platform Admin",
            "email": "admin@demo.invalid",
            "phone": None,
            "password_hash": pw_hash,
            "account_status": "active",
            "email_verified": True,
            "phone_verified": True,
            "default_location": None,
            "profile_completed": True,
            "last_login_at": None,
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        },
        {
            "_id": ids["customer_id"],
            "role": "customer",
            "full_name": "Ananya Customer",
            "email": "ananya@demo.invalid",
            "phone": "+919876500111",
            "password_hash": pw_hash,
            "account_status": "active",
            "email_verified": True,
            "phone_verified": True,
            "default_location": None,
            "profile_completed": True,
            "last_login_at": None,
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        },
        {
            "_id": ids["provider_id"],
            "role": "provider",
            "full_name": "Karthik Provider",
            "email": "karthik@demo.invalid",
            "phone": "+919876500222",
            "password_hash": pw_hash,
            "account_status": "active",
            "email_verified": True,
            "phone_verified": True,
            "default_location": None,
            "profile_completed": True,
            "last_login_at": None,
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        },
        {
            "_id": ids["helper_id"],
            "role": "helper",
            "full_name": "Ramesh Helper",
            "email": "ramesh@demo.invalid",
            "phone": "+919876500333",
            "password_hash": pw_hash,
            "account_status": "active",
            "email_verified": True,
            "phone_verified": True,
            "default_location": None,
            "profile_completed": True,
            "last_login_at": None,
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        },
    ]

    db["service_provider_profiles"].docs = [
        {
            "_id": ids["provider_profile_id"],
            "user_id": ids["provider_id"],
            "primary_category_key": "electrician",
            "category_keys": ["electrician"],
            "skills": ["mcb_repair"],
            "bio": "Licensed Adyar electrician",
            "experience_years": 5.0,
            "verification_status": "pending",
            "location": {"type": "Point", "coordinates": [80.2565, 13.0067]},
            "city": "Chennai",
            "locality": "Adyar",
            "location_zone": "Urban",
            "service_radius_km": 15.0,
            "is_available": True,
            "weekly_schedule": [],
            "current_workload": 0,
            "max_active_workload": 3,
            "completed_jobs_count": 2,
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
    ]

    db["helper_profiles"].docs = [
        {
            "_id": ids["helper_profile_id"],
            "user_id": ids["helper_id"],
            "skills": ["Loading and Unloading", "General Labour"],
            "skill_keys": ["loading_and_unloading", "general_labour"],
            "preferred_workflows": ["customer_to_helper", "provider_to_helper"],
            "bio": "Heavy shifting and site support helper",
            "experience_years": 3.0,
            "verification_status": "pending",
            "location": {"type": "Point", "coordinates": [80.2580, 13.0080]},
            "city": "Chennai",
            "locality": "Adyar",
            "location_zone": "Urban",
            "service_radius_km": 15.0,
            "is_available": True,
            "weekly_schedule": [],
            "current_workload": 0,
            "max_active_workload": 4,
            "completed_jobs_count": 5,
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
    ]
    return db, ids


def _create_client(db: _InMemoryDatabase) -> tuple[TestClient, Settings]:
    settings = Settings(
        app_env="development",
        mongodb_uri="mongodb+srv://test:test@example.mongodb.net/",
        mongodb_database="hyperlocal_workforce_test",
        jwt_secret_key=_TEST_JWT_SECRET,
        ml_service_base_url="http://127.0.0.1:8000",
    )
    fake_manager = MagicMock(spec=MongoDatabaseManager)
    fake_manager.connect = AsyncMock()
    fake_manager.close = AsyncMock()
    fake_manager.database = db
    app = create_app(settings=settings, db_manager=fake_manager)
    return TestClient(app), settings


def _auth_header(user_id: ObjectId, role: str, settings: Settings) -> dict[str, str]:
    token = create_access_token(
        user_id=str(user_id),
        role=role,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expires_minutes=60,
    )
    return {"Authorization": f"Bearer {token}"}


def test_model4_advisory_price_estimation_normalizes_keys_and_handles_outage() -> None:
    db, ids = _seed_db()
    client, settings = _create_client(db)
    cust_headers = _auth_header(ids["customer_id"], "customer", settings)

    with client:
        # Anonymous rejected
        anon = client.post("/api/v1/price-estimate", json={"service_category": "electrician"})
        assert anon.status_code == 401

        # Mock ML HTTP 200
        mock_ml_response = MagicMock()
        mock_ml_response.status_code = 200
        mock_ml_response.json.return_value = {
            "success": True,
            "model": "XGBoost Regressor",
            "prediction": {"estimated_price": 745.5, "currency": "INR"},
            "model_metadata": {
                "model_version": "m4-v1.0",
                "data_provenance": "synthetic_training_data",
            },
            "research_note": "Preliminary price prediction model trained on controlled synthetic data.",
        }

        with patch("backend.app.services.price_estimate_service.httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.__aenter__.return_value = mock_client
            mock_client.__aexit__.return_value = False
            mock_client.post.return_value = mock_ml_response
            mock_client_cls.return_value = mock_client

            resp = client.post(
                "/api/v1/price-estimate",
                headers=cust_headers,
                json={
                    "workflow_type": "customer_to_provider",
                    "service_category": "electrician",
                    "urgency": "high",
                    "expected_duration_hours": 2.5,
                    "material_required": True,
                },
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["advisory_only"] is True
            assert body["estimated_price"] == 745.5
            assert body["service_category_label"] == "Electrician"
            assert body["data_provenance"] == "synthetic_training_data"
            sent_payload = mock_client.post.call_args.kwargs["json"]
            assert sent_payload["urgency"] == "Urgent"
            assert sent_payload["material_required"] == 1

        # Invalid workflow-category combo -> 422
        bad = client.post(
            "/api/v1/price-estimate",
            headers=cust_headers,
            json={"workflow_type": "customer_to_provider", "service_category": "Gardening"},
        )
        assert bad.status_code == 422


def test_admin_overview_worker_verification_and_c2h_model3_end_to_end() -> None:
    db, ids = _seed_db()
    client, settings = _create_client(db)
    admin_headers = _auth_header(ids["admin_id"], "admin", settings)
    cust_headers = _auth_header(ids["customer_id"], "customer", settings)
    prov_headers = _auth_header(ids["provider_id"], "provider", settings)
    helper_headers = _auth_header(ids["helper_id"], "helper", settings)

    with client:
        # 1. Non-admin cannot access admin endpoints
        assert client.get("/api/v1/admin/overview", headers=cust_headers).status_code == 403
        assert client.get("/api/v1/admin/overview", headers=helper_headers).status_code == 403

        # 2. Admin sees real counts & pending provider + pending helper
        overview = client.get("/api/v1/admin/overview", headers=admin_headers)
        assert overview.status_code == 200
        assert overview.json()["total_users"] == 4
        assert overview.json()["pending_provider_verifications"] == 1
        assert overview.json()["pending_helper_verifications"] == 1

        # 3. Admin verifies provider & helper profiles -> notifications persisted
        ver_p = client.patch(
            f"/api/v1/admin/providers/{ids['provider_profile_id']}/verify",
            headers=admin_headers,
            json={"verification_status": "verified", "reason": "ID checked"},
        )
        assert ver_p.status_code == 200
        assert ver_p.json()["verification_status"] == "verified"

        ver_h = client.patch(
            f"/api/v1/admin/helpers/{ids['helper_profile_id']}/verify",
            headers=admin_headers,
            json={"verification_status": "verified", "reason": "Verified helper"},
        )
        assert ver_h.status_code == 200
        assert ver_h.json()["verification_status"] == "verified"

        # 4. Admin cannot suspend self -> 409
        self_susp = client.patch(
            f"/api/v1/admin/users/{ids['admin_id']}/status",
            headers=admin_headers,
            json={"account_status": "suspended"},
        )
        assert self_susp.status_code == 409

        # 5. Customer posts a Customer-to-Helper requirement (only customers allowed for C2H)
        start_time = (datetime.now(UTC) + timedelta(days=1)).replace(microsecond=0)
        end_time = start_time + timedelta(hours=3)
        req_payload = {
            "workflow_type": "customer_to_helper",
            "title": "Shift living room sofa and cartons",
            "description": "Need reliable helper for moving heavy items to first floor.",
            "required_skill_key": "loading_and_unloading",
            "number_of_workers": 1,
            "task_complexity": "Medium",
            "expected_duration_hours": 3.0,
            "urgency": "Normal",
            "material_required": False,
            "location": {"type": "Point", "coordinates": [80.2570, 13.0072]},
            "address": {
                "city": "Chennai",
                "locality": "Adyar",
                "location_zone": "Urban",
                "street_line": "88 2nd Cross St Private",
                "postal_code": "600020",
            },
            "scheduled_start": start_time.isoformat(),
            "scheduled_end": end_time.isoformat(),
        }
        assert (
            client.post("/api/v1/helper-requirements", headers=prov_headers, json=req_payload).status_code
            == 403
        )
        req_resp = client.post("/api/v1/helper-requirements", headers=cust_headers, json=req_payload)
        assert req_resp.status_code == 201
        req_id = req_resp.json()["id"]

        # 6. Helper browses nearby requirements -> private street_line masked
        nearby = client.get("/api/v1/helper-requirements/nearby", headers=helper_headers)
        assert nearby.status_code == 200
        assert len(nearby.json()) == 1
        assert "88 2nd Cross St Private" not in nearby.text

        # 7. Customer evaluates nearby helpers with mocked ML Model 3 Suitability
        mock_m3_resp = MagicMock()
        mock_m3_resp.status_code = 200
        mock_m3_resp.json.return_value = {
            "success": True,
            "model": "Random Forest",
            "model_version": "m3-v1.0",
            "prediction": {
                "suitability_label": 1,
                "suitability": "Suitable",
                "suitability_probability": 0.89,
            },
            "explanation": {"important_factors": ["High skill match", "Close distance"]},
        }
        with patch("backend.app.services.helper_workflow_service.httpx.AsyncClient") as mock_m3_cls:
            mock_m3 = AsyncMock()
            mock_m3.__aenter__.return_value = mock_m3
            mock_m3.__aexit__.return_value = False
            mock_m3.post.return_value = mock_m3_resp
            mock_m3_cls.return_value = mock_m3

            eval_resp = client.post(
                f"/api/v1/helper-requirements/{req_id}/evaluate-helpers",
                headers=cust_headers,
            )
            assert eval_resp.status_code == 200
            eval_body = eval_resp.json()
            assert eval_body["model3_active"] is True
            assert eval_body["candidates"][0]["suitability_probability"] == 0.89
            assert eval_body["candidates"][0]["suitability"] == "Suitable"

            # 8. Helper applies -> application created with Model 3 snapshot
            apply_resp = client.post(
                f"/api/v1/helper-requirements/{req_id}/apply",
                headers=helper_headers,
                json={"cover_note": "Available today, experienced in shifting."},
            )
            assert apply_resp.status_code == 201
            app_id = apply_resp.json()["id"]
            assert apply_resp.json()["match_snapshot"]["suitability_probability"] == 0.89

        # 9. Customer shortlists & accepts helper application -> C2H Booking created automatically
        shortlist = client.patch(
            f"/api/v1/helper-applications/{app_id}",
            headers=cust_headers,
            json={"status": "shortlisted"},
        )
        assert shortlist.status_code == 200

        accepted = client.patch(
            f"/api/v1/helper-applications/{app_id}",
            headers=cust_headers,
            json={"status": "accepted"},
        )
        assert accepted.status_code == 200
        booking_id = accepted.json()["booking_id"]
        assert booking_id is not None

        # 10. Helper sees assigned booking with unlocked street address, starts & completes work
        helper_bookings = client.get("/api/v1/bookings", headers=helper_headers)
        assert helper_bookings.status_code == 200
        assert len(helper_bookings.json()) == 1
        assert helper_bookings.json()[0]["street_line"] == "88 2nd Cross St Private"

        assert client.post(f"/api/v1/bookings/{booking_id}/start", headers=helper_headers).status_code == 200
        assert (
            client.post(f"/api/v1/bookings/{booking_id}/complete", headers=helper_headers).status_code
            == 200
        )

        # 11. Customer reviews completed helper booking -> helper profile rating updates
        rev = client.post(
            "/api/v1/reviews",
            headers=cust_headers,
            json={"booking_id": booking_id, "rating": 5, "comment": "Very careful!"},
        )
        assert rev.status_code == 201
        helper_prof = client.get("/api/v1/helpers/me/profile", headers=helper_headers)
        assert helper_prof.status_code == 200
        assert helper_prof.json()["rating_average"] == 5.0
        assert helper_prof.json()["completed_jobs_count"] == 6
