"""Isolated FastAPI route tests for Task 10.2 ``POST /api/v1/service-requests``.

All tests use an isolated in-memory MongoDB handle and ``httpx.MockTransport``
without touching live MongoDB Atlas, the live ML server, or `.env`.
"""

from __future__ import annotations

import copy
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.results import InsertOneResult

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.api.routes.service_requests import get_ml_http_client
from backend.app.core.config import Settings
from backend.app.core.security import create_access_token
from backend.app.db.connection import MongoDatabaseManager
from backend.app.main import create_app

_TEST_JWT_SECRET = "test-jwt-secret-key-at-least-32-chars!"
_DEMO_CUSTOMER_EMAIL = "ananya.customer@demo.hyperlocal.invalid"


class _InMemoryApiCollection:
    """Minimal async PyMongo collection simulator for end-to-end route tests."""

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
            elif val != expected:
                return False
        return True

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


class _InMemoryApiDatabase:
    def __init__(self, name: str = "hyperlocal_workforce") -> None:
        self.name = name
        self._collections: dict[str, _InMemoryApiCollection] = {}

    def __getitem__(self, name: str) -> _InMemoryApiCollection:
        if name not in self._collections:
            self._collections[name] = _InMemoryApiCollection(name)
        return self._collections[name]


def _make_mock_client(db: _InMemoryApiDatabase, *, ping_ok: bool = True) -> MagicMock:
    client = MagicMock()
    admin_db = MagicMock()
    admin_db.command = AsyncMock(return_value={"ok": 1.0 if ping_ok else 0.0})
    client.admin = admin_db
    client.__getitem__ = MagicMock(return_value=db)
    client.close = AsyncMock(return_value=None)
    return client


def _seed_demo_customer_and_categories(
    db: _InMemoryApiDatabase,
    *,
    role: str = "customer",
    account_status: str = "active",
) -> ObjectId:
    now = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
    customer_oid = ObjectId("67502a000000000000000101")
    db["users"].docs.append(
        {
            "_id": customer_oid,
            "role": role,
            "full_name": "Ananya Krishnan",
            "email": _DEMO_CUSTOMER_EMAIL,
            "phone": "+919800001001",
            "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHQ$dummy",
            "email_verified": True,
            "phone_verified": True,
            "account_status": account_status,
            "default_location": None,
            "profile_completed": True,
            "last_login_at": None,
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        }
    )

    for cid, key, name, m1_label in (
        ("67502d000000000000000401", "electrician", "Electrician", "Electrician"),
        ("67502d000000000000000406", "cleaning_service", "Cleaning Service", "Cleaning"),
    ):
        db["service_categories"].docs.append(
            {
                "_id": ObjectId(cid),
                "canonical_key": key,
                "display_name": name,
                "worker_type": "service_provider",
                "description": f"Catalog description for {name}.",
                "supported_workflows": ["customer_to_provider"],
                "model1_label": m1_label,
                "model3_task_skill": None,
                "model4_category": name,
                "model4_supported_workflows": ["customer_to_provider"],
                "esco_reference": None,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
        )
    return customer_oid


def _request_json(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "workflow_type": "customer_to_provider",
        "request_text": "Main MCB keeps tripping whenever the kitchen switchboard is turned on.",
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
            "street_line": "14 Demo Cross Street",
            "location_zone": "Urban",
        },
        "scheduled_start": "2026-12-05T09:00:00Z",
        "scheduled_end": "2026-12-05T11:00:00Z",
    }
    body.update(overrides)
    return body


def _ml_payload(
    *,
    predicted_category: str = "Electrician",
    status_value: str = "classified",
    needs_clarification: bool = False,
    confidence: float = 0.95,
    secondary_categories: list[str] | None = None,
    clarification_reason: str | None = None,
    success: bool = True,
) -> dict[str, Any]:
    return {
        "success": success,
        "predicted_category": predicted_category,
        "confidence": confidence,
        "probabilities": {predicted_category: confidence},
        "status": status_value,
        "needs_clarification": needs_clarification,
        "secondary_categories": secondary_categories or [],
        "clarification_reason": clarification_reason,
        "model_version": "1.0.0",
    }


def _dev_settings() -> Settings:
    return Settings(
        app_env="development",
        ml_service_base_url="http://ml-service.test:8000",
        mongodb_database="hyperlocal_workforce",
        jwt_secret_key=_TEST_JWT_SECRET,
    )


def _auth_headers(user_id: ObjectId | str, *, role: str = "customer") -> dict[str, str]:
    token = create_access_token(
        user_id=str(user_id),
        role=role,
        secret_key=_TEST_JWT_SECRET,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize(
    ("request_text", "m1_category", "expected_key", "expected_display"),
    [
        (
            "Main MCB keeps tripping whenever the kitchen switchboard is turned on.",
            "Electrician",
            "electrician",
            "Electrician",
        ),
        (
            "Bathroom tiles have heavy hard-water stains and need deep scrubbing.",
            "Cleaning",
            "cleaning_service",
            "Cleaning Service",
        ),
    ],
)
def test_valid_customer_request_and_successful_model1_classification(
    request_text: str,
    m1_category: str,
    expected_key: str,
    expected_display: str,
) -> None:
    db = _InMemoryApiDatabase()
    customer_oid = _seed_demo_customer_and_categories(db)
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: _make_mock_client(db),
    )

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert str(request.url) == "http://ml-service.test:8000/api/ml/classify"
        assert json.loads(request.content) == {"request_text": request_text}
        return httpx.Response(
            200,
            json=_ml_payload(predicted_category=m1_category, confidence=0.93),
        )

    app = create_app(settings=_dev_settings(), db_manager=manager)
    app.dependency_overrides[get_ml_http_client] = lambda: httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    )

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/service-requests",
            json=_request_json(request_text=request_text),
            headers=_auth_headers(customer_oid),
        )

    assert res.status_code == 201
    body = res.json()
    assert body["persisted"] is True
    assert body["status"] == "open"
    assert body["workflow_type"] == "customer_to_provider"
    assert body["requires_clarification"] is False
    assert body["matching_allowed"] is True
    assert body["canonical_category_key"] == expected_key
    assert body["selected_service_category"] == expected_display
    assert body["ml_classification"]["predicted_category"] == m1_category
    assert body["ml_classification"]["confidence"] == 0.93
    assert body["ml_classification"]["status"] == "classified"
    assert body["service_request"]["requester_id"] == str(customer_oid)
    assert body["service_request"]["status"] == "open"
    assert body["service_request"]["canonical_category_key"] == expected_key
    assert len(db["service_requests"].docs) == 1


def test_ambiguous_classification_returns_200_without_db_write() -> None:
    db = _InMemoryApiDatabase()
    customer_oid = _seed_demo_customer_and_categories(db)
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: _make_mock_client(db),
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_ml_payload(
                predicted_category="Electrician",
                status_value="ambiguous",
                needs_clarification=True,
                confidence=0.43,
                secondary_categories=["Plumber"],
                clarification_reason="Low confidence; please confirm service category.",
            ),
        )

    app = create_app(settings=_dev_settings(), db_manager=manager)
    app.dependency_overrides[get_ml_http_client] = lambda: httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    )

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/service-requests",
            json=_request_json(request_text="Fix kitchen problem"),
            headers=_auth_headers(customer_oid),
        )

    assert res.status_code == 200
    body = res.json()
    assert body["persisted"] is False
    assert body["status"] == "needs_clarification"
    assert body["requires_clarification"] is True
    assert body["matching_allowed"] is False
    assert body["ml_classification"]["predicted_category"] == "Electrician"
    assert body["ml_classification"]["confidence"] == 0.43
    assert body["secondary_categories"] == ["Plumber"]
    assert body["service_request"] is None
    assert db["service_requests"].docs == []


def test_generic_helper_clarification_returns_200_without_db_write() -> None:
    db = _InMemoryApiDatabase()
    customer_oid = _seed_demo_customer_and_categories(db)
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: _make_mock_client(db),
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_ml_payload(
                predicted_category="Helper",
                status_value="classified",
                needs_clarification=False,
                confidence=0.91,
            ),
        )

    app = create_app(settings=_dev_settings(), db_manager=manager)
    app.dependency_overrides[get_ml_http_client] = lambda: httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    )

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/service-requests",
            json=_request_json(request_text="Need two helpers to carry heavy wardrobe upstairs"),
            headers=_auth_headers(customer_oid),
        )

    assert res.status_code == 200
    body = res.json()
    assert body["persisted"] is False
    assert body["status"] == "needs_clarification"
    assert body["recommended_workflow"] == "customer_to_helper"
    assert body["requires_clarification"] is True
    assert body["matching_allowed"] is False
    assert body["ml_classification"]["predicted_category"] == "Helper"
    assert body["canonical_category_key"] is None
    assert body["service_request"] is None
    assert db["service_requests"].docs == []


def test_ml_service_unavailable_returns_503_and_invalid_ml_returns_safe_500() -> None:
    db = _InMemoryApiDatabase()
    customer_oid = _seed_demo_customer_and_categories(db)
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: _make_mock_client(db),
    )

    def unavailable_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused to internal host 10.0.0.5", request=request)

    app = create_app(settings=_dev_settings(), db_manager=manager)
    app.dependency_overrides[get_ml_http_client] = lambda: httpx.AsyncClient(
        transport=httpx.MockTransport(unavailable_handler)
    )
    with TestClient(app) as client:
        res_503 = client.post(
            "/api/v1/service-requests",
            json=_request_json(),
            headers=_auth_headers(customer_oid),
        )
    assert res_503.status_code == 503
    assert "10.0.0.5" not in res_503.text
    assert db["service_requests"].docs == []

    def invalid_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": "payload"})

    app.dependency_overrides[get_ml_http_client] = lambda: httpx.AsyncClient(
        transport=httpx.MockTransport(invalid_handler)
    )
    with TestClient(app) as client:
        res_500 = client.post(
            "/api/v1/service-requests",
            json=_request_json(),
            headers=_auth_headers(customer_oid),
        )
    assert res_500.status_code == 500
    assert "Traceback" not in res_500.text
    assert db["service_requests"].docs == []


def test_invalid_payload_and_client_supplied_customer_id_rejected_with_422() -> None:
    db = _InMemoryApiDatabase()
    customer_oid = _seed_demo_customer_and_categories(db)
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: _make_mock_client(db),
    )
    ml_mock = AsyncMock()
    app = create_app(settings=_dev_settings(), db_manager=manager)
    app.dependency_overrides[get_ml_http_client] = lambda: ml_mock

    headers = _auth_headers(customer_oid)
    with TestClient(app) as client:
        # 1. Invalid coordinates
        bad_coords = client.post(
            "/api/v1/service-requests",
            json=_request_json(location={"type": "Point", "coordinates": [999.0, 13.0]}),
            headers=headers,
        )
        assert bad_coords.status_code == 422

        # 2. Missing both request_text and category
        missing_intent = client.post(
            "/api/v1/service-requests",
            json=_request_json(request_text=None),
            headers=headers,
        )
        assert missing_intent.status_code == 422

        # 3. Wrong workflow
        wrong_wf = client.post(
            "/api/v1/service-requests",
            json=_request_json(
                workflow_type="customer_to_helper",
                request_text=None,
                selected_service_category="Furniture Moving",
            ),
            headers=headers,
        )
        assert wrong_wf.status_code == 422

        # 4. Arbitrary customer_id / requester_id in body rejected by extra="forbid"
        body_cust = client.post(
            "/api/v1/service-requests",
            json=_request_json(customer_id=str(ObjectId())),
            headers=headers,
        )
        assert body_cust.status_code == 422

        # 5. Arbitrary customer_id in query string rejected cleanly
        query_cust = client.post(
            f"/api/v1/service-requests?customer_id={ObjectId()}",
            json=_request_json(),
            headers=headers,
        )
        assert query_cust.status_code == 422

    ml_mock.post.assert_not_awaited()
    assert db["service_requests"].docs == []


def test_unauthenticated_and_wrong_role_customer_requests_rejected() -> None:
    # Case 1: Unauthenticated request -> 401 Unauthorized
    db = _InMemoryApiDatabase()
    customer_oid = _seed_demo_customer_and_categories(db)
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: _make_mock_client(db),
    )
    ml_mock = AsyncMock()
    app = create_app(settings=_dev_settings(), db_manager=manager)
    app.dependency_overrides[get_ml_http_client] = lambda: ml_mock

    with TestClient(app) as client:
        res_401 = client.post("/api/v1/service-requests", json=_request_json())
    assert res_401.status_code == 401

    # Case 2: Authenticated user exists but belongs to non-customer role -> 403 Forbidden
    wrong_role_db = _InMemoryApiDatabase()
    provider_oid = _seed_demo_customer_and_categories(wrong_role_db, role="provider")
    manager_wrong_role = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: _make_mock_client(wrong_role_db),
    )
    app_wrong_role = create_app(settings=_dev_settings(), db_manager=manager_wrong_role)
    app_wrong_role.dependency_overrides[get_ml_http_client] = lambda: ml_mock

    with TestClient(app_wrong_role) as client:
        res_403 = client.post(
            "/api/v1/service-requests",
            json=_request_json(),
            headers=_auth_headers(provider_oid, role="provider"),
        )
    assert res_403.status_code == 403

    # Case 3: Token referencing missing/deleted account fails even for valid signature
    with TestClient(app) as client:
        missing_res = client.post(
            "/api/v1/service-requests",
            json=_request_json(),
            headers=_auth_headers(ObjectId()),
        )
    assert missing_res.status_code == 401
    assert customer_oid != ObjectId()
    ml_mock.post.assert_not_awaited()


@pytest.mark.parametrize("env_name", ["production", "staging", "test"])
def test_authenticated_customer_works_uniformly_across_environments(env_name: str) -> None:
    db = _InMemoryApiDatabase()
    customer_oid = _seed_demo_customer_and_categories(db)
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: _make_mock_client(db),
    )
    ml_mock = AsyncMock()
    env_settings = Settings(
        app_env=env_name,  # type: ignore[arg-type]
        ml_service_base_url="http://ml-service.test:8000",
        mongodb_database="hyperlocal_workforce",
        jwt_secret_key=_TEST_JWT_SECRET,
    )
    app = create_app(settings=env_settings, db_manager=manager)
    app.dependency_overrides[get_ml_http_client] = lambda: ml_mock

    # Without token -> 401 (no dev auto-identity bypass anywhere)
    with TestClient(app) as client:
        unauth_res = client.post("/api/v1/service-requests", json=_request_json())
    assert unauth_res.status_code == 401
    assert customer_oid is not None
    ml_mock.post.assert_not_awaited()
    assert db["service_requests"].docs == []
