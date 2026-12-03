"""Isolated FastAPI route tests for authentication, registration, JWT, and RBAC."""

from __future__ import annotations

import copy
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import jwt
import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError
from pymongo.results import DeleteResult, InsertOneResult

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings
from backend.app.core.security import create_access_token, hash_password
from backend.app.db.connection import MongoDatabaseManager
from backend.app.main import create_app

_TEST_JWT_SECRET = "test-jwt-secret-key-at-least-32-chars!"


class _InMemoryAuthCollection:
    def __init__(self, name: str) -> None:
        self.name = name
        self.docs: list[dict[str, Any]] = []
        self.raise_duplicate_on_insert = False

    @staticmethod
    def _matches(doc: dict[str, Any], query: dict[str, Any]) -> bool:
        for key, expected in query.items():
            val = doc.get(key)
            if isinstance(expected, dict):
                if "$ne" in expected and val == expected["$ne"]:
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

    async def insert_one(self, doc: dict[str, Any]) -> InsertOneResult:
        if self.raise_duplicate_on_insert:
            raise DuplicateKeyError("E11000 duplicate key error")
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
                if "$set" in update:
                    existing.update(copy.deepcopy(update["$set"]))
                return self._project(existing, projection)
        return None

    async def delete_one(self, query: dict[str, Any]) -> DeleteResult:
        for idx, existing in enumerate(self.docs):
            if self._matches(existing, query):
                self.docs.pop(idx)
                return DeleteResult({"n": 1}, acknowledged=True)
        return DeleteResult({"n": 0}, acknowledged=True)


class _InMemoryAuthDatabase:
    def __init__(self) -> None:
        self.collections: dict[str, _InMemoryAuthCollection] = {}

    def __getitem__(self, name: str) -> _InMemoryAuthCollection:
        if name not in self.collections:
            self.collections[name] = _InMemoryAuthCollection(name)
        return self.collections[name]


def _seed_categories(db: _InMemoryAuthDatabase) -> None:
    now = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
    db["service_categories"].docs.append(
        {
            "_id": ObjectId("67502d000000000000000401"),
            "canonical_key": "electrician",
            "display_name": "Electrician",
            "worker_type": "service_provider",
            "description": "Residential electrical wiring and repairs.",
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
    )


def _make_auth_app(db: _InMemoryAuthDatabase) -> Any:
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


def test_register_customer_login_me_and_logout_flow() -> None:
    db = _InMemoryAuthDatabase()
    _seed_categories(db)
    app = _make_auth_app(db)

    payload = {
        "role": "customer",
        "full_name": "Priya Natarajan",
        "email": "Priya.Customer@Example.com ",
        "password": "StrongPass123",
        "phone": "+919800001122",
        "default_location": {
            "type": "Point",
            "coordinates": [80.2496, 13.0102],
            "city": "Chennai",
            "locality": "Guindy",
            "postal_code": "600032",
        },
    }

    with TestClient(app) as client:
        reg_res = client.post("/api/v1/auth/register", json=payload)
        assert reg_res.status_code == 201
        reg_body = reg_res.json()
        assert reg_body["authenticated"] is True
        assert reg_body["user"]["email"] == "priya.customer@example.com"
        assert reg_body["user"]["role"] == "customer"
        assert "password_hash" not in reg_res.text
        assert "StrongPass123" not in reg_res.text
        assert "hw_access_token" in client.cookies

        me_res = client.get("/api/v1/auth/me")
        assert me_res.status_code == 200
        assert me_res.json()["user"]["email"] == "priya.customer@example.com"

        logout_res = client.post("/api/v1/auth/logout")
        assert logout_res.status_code == 200
        assert logout_res.json()["authenticated"] is False

        me_after_logout = client.get("/api/v1/auth/me")
        assert me_after_logout.status_code == 401

        login_res = client.post(
            "/api/v1/auth/login",
            json={"email": "priya.customer@example.com", "password": "StrongPass123"},
        )
        assert login_res.status_code == 200
        assert login_res.json()["user"]["last_login_at"] is not None
        assert "password_hash" not in login_res.text

    stored_user = db["users"].docs[0]
    assert stored_user["password_hash"].startswith("$argon2id$")


def test_register_provider_and_helper_creates_worker_profiles_and_rolls_back_on_error() -> None:
    db = _InMemoryAuthDatabase()
    _seed_categories(db)
    app = _make_auth_app(db)

    provider_payload = {
        "role": "provider",
        "full_name": "Suresh Electricals",
        "email": "suresh.provider@example.com",
        "password": "ProviderPass99",
        "phone": "+919800001133",
        "provider_profile": {
            "primary_category_key": "electrician",
            "category_keys": ["electrician"],
            "skills": ["MCB Wiring", "Inverter Setup"],
            "bio": "Certified domestic electrical specialist.",
            "experience_years": 5.0,
            "location": {"type": "Point", "coordinates": [80.2565, 13.0067]},
            "city": "Chennai",
            "locality": "Adyar",
            "location_zone": "Urban",
            "service_radius_km": 15.0,
            "is_available": True,
            "max_active_workload": 3,
        },
    }

    helper_payload = {
        "role": "helper",
        "full_name": "Raju Helper",
        "email": "raju.helper@example.com",
        "password": "HelperPass99",
        "helper_profile": {
            "skill_keys": ["loading_and_unloading", "furniture_moving"],
            "preferred_workflows": ["customer_to_helper", "provider_to_helper"],
            "experience_years": 2.5,
            "location": {"type": "Point", "coordinates": [80.2206, 13.0358]},
            "city": "Chennai",
            "locality": "T. Nagar",
            "location_zone": "Urban",
            "service_radius_km": 12.0,
            "is_available": True,
        },
    }

    with TestClient(app) as client:
        prov_res = client.post("/api/v1/auth/register", json=provider_payload)
        assert prov_res.status_code == 201
        prov_body = prov_res.json()
        assert prov_body["provider_profile"]["primary_category_key"] == "electrician"
        assert prov_body["provider_profile"]["verification_status"] == "pending"

        help_res = client.post("/api/v1/auth/register", json=helper_payload)
        assert help_res.status_code == 201
        help_body = help_res.json()
        assert help_body["helper_profile"]["skill_keys"] == [
            "loading_and_unloading",
            "furniture_moving",
        ]
        assert help_body["helper_profile"]["verification_status"] == "pending"

        # Confirm rollback if profile insertion fails
        db["service_provider_profiles"].raise_duplicate_on_insert = True
        fail_payload = copy.deepcopy(provider_payload)
        fail_payload["email"] = "rollback.provider@example.com"
        fail_payload["phone"] = "+919800001199"
        rollback_res = client.post("/api/v1/auth/register", json=fail_payload)
        assert rollback_res.status_code == 409

    emails_in_db = [u["email"] for u in db["users"].docs]
    assert "rollback.provider@example.com" not in emails_in_db


def test_registration_rejects_admin_duplicate_invalid_email_and_weak_password() -> None:
    db = _InMemoryAuthDatabase()
    _seed_categories(db)
    app = _make_auth_app(db)

    with TestClient(app) as client:
        # 1. Admin self-registration forbidden
        admin_res = client.post(
            "/api/v1/auth/register",
            json={
                "role": "admin",
                "full_name": "Evil Admin",
                "email": "admin@example.com",
                "password": "AdminPass123",
            },
        )
        assert admin_res.status_code == 422

        # 2. Invalid email
        bad_email = client.post(
            "/api/v1/auth/register",
            json={
                "role": "customer",
                "full_name": "Bad Email",
                "email": "not-an-email",
                "password": "ValidPass123",
            },
        )
        assert bad_email.status_code == 422

        # 3. Weak password (missing digits / too short)
        weak_pass = client.post(
            "/api/v1/auth/register",
            json={
                "role": "customer",
                "full_name": "Weak Pass",
                "email": "weak@example.com",
                "password": "onlyletters",
            },
        )
        assert weak_pass.status_code == 422

        # 4. Duplicate email -> 409
        valid = {
            "role": "customer",
            "full_name": "First Customer",
            "email": "dup@example.com",
            "password": "ValidPass123",
        }
        assert client.post("/api/v1/auth/register", json=valid).status_code == 201
        dup_res = client.post("/api/v1/auth/register", json=valid)
        assert dup_res.status_code == 409


@pytest.mark.parametrize(
    ("account_status", "deleted_at", "expected_code"),
    [
        ("suspended", None, 403),
        ("deactivated", None, 403),
        ("deleted", datetime(2026, 12, 3, 12, 0, tzinfo=UTC), 403),
    ],
)
def test_login_and_me_reject_wrong_password_deleted_and_inactive_accounts(
    account_status: str,
    deleted_at: datetime | None,
    expected_code: int,
) -> None:
    db = _InMemoryAuthDatabase()
    uid = ObjectId()
    now = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
    db["users"].docs.append(
        {
            "_id": uid,
            "role": "customer",
            "full_name": "Blocked User",
            "email": "blocked@example.com",
            "phone": None,
            "password_hash": hash_password("BlockedPass123"),
            "email_verified": True,
            "phone_verified": False,
            "account_status": account_status,
            "default_location": None,
            "profile_completed": True,
            "last_login_at": None,
            "deleted_at": deleted_at,
            "created_at": now,
            "updated_at": now,
        }
    )
    app = _make_auth_app(db)

    with TestClient(app) as client:
        # Wrong password returns 401 before revealing account status
        bad_pw = client.post(
            "/api/v1/auth/login",
            json={"email": "blocked@example.com", "password": "WrongPassword9"},
        )
        assert bad_pw.status_code == 401

        # Matching password on deleted/suspended/deactivated account returns 403
        blocked_login = client.post(
            "/api/v1/auth/login",
            json={"email": "blocked@example.com", "password": "BlockedPass123"},
        )
        assert blocked_login.status_code == expected_code

        # Even if holding a signed token, deleted/inactive account is rejected on /auth/me
        token = create_access_token(
            user_id=str(uid), role="customer", secret_key=_TEST_JWT_SECRET
        )
        me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me_res.status_code == expected_code


def test_expired_and_invalid_tokens_rejected_with_401() -> None:
    db = _InMemoryAuthDatabase()
    uid = ObjectId()
    now = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
    db["users"].docs.append(
        {
            "_id": uid,
            "role": "customer",
            "full_name": "Active User",
            "email": "active@example.com",
            "phone": None,
            "password_hash": hash_password("ActivePass123"),
            "email_verified": True,
            "phone_verified": False,
            "account_status": "active",
            "default_location": None,
            "profile_completed": True,
            "last_login_at": None,
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        }
    )
    app = _make_auth_app(db)

    expired_token = jwt.encode(
        {
            "sub": str(uid),
            "role": "customer",
            "type": "access",
            "jti": "expired-token",
            "iat": int(time.time()) - 200,
            "exp": int(time.time()) - 100,
        },
        _TEST_JWT_SECRET,
        algorithm="HS256",
    )

    with TestClient(app) as client:
        exp_res = client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"}
        )
        assert exp_res.status_code == 401
        assert "expired" in exp_res.json()["detail"].lower()

        bad_sig = client.get(
            "/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}
        )
        assert bad_sig.status_code == 401

        bad_header = client.get(
            "/api/v1/auth/me", headers={"Authorization": "Basic dXNlcjpwYXNz"}
        )
        assert bad_header.status_code == 401
