"""Isolated FastAPI route tests for public ``GET /api/v1/service-categories``."""

from __future__ import annotations

import copy
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.errors import PyMongoError

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings
from backend.app.db.connection import MongoDatabaseManager
from backend.app.main import create_app


class _FakeCategoryCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = list(docs)

    def sort(self, sort_spec: list[tuple[str, int]]) -> "_FakeCategoryCursor":
        for field, direction in reversed(sort_spec):
            self._docs.sort(key=lambda doc: doc.get(field, ""), reverse=(direction < 0))
        return self

    def skip(self, count: int) -> "_FakeCategoryCursor":
        self._docs = self._docs[count:]
        return self

    def limit(self, count: int) -> "_FakeCategoryCursor":
        self._docs = self._docs[:count]
        return self

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        if length is not None:
            return list(self._docs[:length])
        return list(self._docs)

    def __aiter__(self) -> "_FakeCategoryCursor":
        self._index = 0
        return self

    async def __anext__(self) -> dict[str, Any]:
        if self._index >= len(self._docs):
            raise StopAsyncIteration
        item = self._docs[self._index]
        self._index += 1
        return item


class _InMemoryCategoryCollection:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self.docs = [copy.deepcopy(doc) for doc in docs]

    @staticmethod
    def _matches(doc: dict[str, Any], query: dict[str, Any]) -> bool:
        for key, expected in query.items():
            val = doc.get(key)
            if isinstance(val, list) and not isinstance(expected, list):
                if expected not in val:
                    return False
            elif val != expected:
                return False
        return True

    def find(self, query: dict[str, Any]) -> _FakeCategoryCursor:
        matched = [copy.deepcopy(doc) for doc in self.docs if self._matches(doc, query)]
        return _FakeCategoryCursor(matched)


def _sample_category_docs() -> list[dict[str, Any]]:
    now = datetime.now(UTC)
    return [
        {
            "_id": ObjectId("67502d000000000000000401"),
            "canonical_key": "electrician",
            "display_name": "Electrician",
            "worker_type": "service_provider",
            "description": "Residential electrical wiring and circuit repairs.",
            "supported_workflows": ["customer_to_provider"],
            "model1_label": "Electrician",
            "model3_task_skill": None,
            "model4_category": "Electrician",
            "model4_supported_workflows": ["customer_to_provider"],
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        },
        {
            "_id": ObjectId("67502d000000000000000406"),
            "canonical_key": "cleaning_service",
            "display_name": "Cleaning Service",
            "worker_type": "service_provider",
            "description": "Deep home and appliance cleaning services.",
            "supported_workflows": ["customer_to_provider"],
            "model1_label": "Cleaning",
            "model3_task_skill": None,
            "model4_category": "Cleaning Service",
            "model4_supported_workflows": ["customer_to_provider"],
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        },
        {
            "_id": ObjectId("67502d000000000000000407"),
            "canonical_key": "loading_and_unloading",
            "display_name": "Loading and Unloading",
            "worker_type": "helper",
            "description": "General helper loading and shifting support.",
            "supported_workflows": ["customer_to_helper", "provider_to_helper"],
            "model1_label": "Helper",
            "model3_task_skill": "Loading and Unloading",
            "model4_category": "Loading and Unloading",
            "model4_supported_workflows": ["customer_to_helper", "provider_to_helper"],
            "is_active": False,
            "created_at": now,
            "updated_at": now,
        },
    ]


def _make_test_app(categories_collection: Any) -> Any:
    client = MagicMock()
    client.admin = MagicMock()
    client.admin.command = AsyncMock(return_value={"ok": 1.0})
    client.close = AsyncMock(return_value=None)
    fake_db = MagicMock()
    fake_db.__getitem__.side_effect = (
        lambda name: categories_collection if name == "service_categories" else MagicMock()
    )
    client.__getitem__ = MagicMock(return_value=fake_db)

    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: client,
    )
    return create_app(
        settings=Settings(app_env="development"),
        db_manager=manager,
    )


def test_list_service_categories_returns_only_active_items() -> None:
    app = _make_test_app(_InMemoryCategoryCollection(_sample_category_docs()))

    with TestClient(app) as client:
        response = client.get("/api/v1/service-categories")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_count"] == 2
    assert [item["canonical_key"] for item in payload["categories"]] == [
        "cleaning_service",
        "electrician",
    ]
    assert all(item["is_active"] is True for item in payload["categories"])
    assert "created_at" not in payload["categories"][0]


def test_list_service_categories_filters_by_worker_type_and_workflow() -> None:
    app = _make_test_app(_InMemoryCategoryCollection(_sample_category_docs()))

    with TestClient(app) as client:
        res = client.get(
            "/api/v1/service-categories",
            params={
                "worker_type": "service_provider",
                "workflow_type": "customer_to_provider",
                "limit": 10,
            },
        )
        helper_res = client.get(
            "/api/v1/service-categories",
            params={"worker_type": "helper"},
        )

    assert res.status_code == 200
    assert res.json()["total_count"] == 2
    assert helper_res.status_code == 200
    assert helper_res.json() == {"total_count": 0, "categories": []}


def test_list_service_categories_validates_query_parameters() -> None:
    app = _make_test_app(_InMemoryCategoryCollection([]))

    with TestClient(app) as client:
        bad_worker = client.get("/api/v1/service-categories?worker_type=admin")
        bad_workflow = client.get("/api/v1/service-categories?workflow_type=invalid_flow")
        bad_limit = client.get("/api/v1/service-categories?limit=0")

    assert bad_worker.status_code == 422
    assert bad_workflow.status_code == 422
    assert bad_limit.status_code == 422


def test_list_service_categories_handles_database_failure_safely() -> None:
    broken_collection = MagicMock()
    broken_collection.find.side_effect = PyMongoError("internal cluster secret address")
    app = _make_test_app(broken_collection)

    with TestClient(app) as client:
        response = client.get("/api/v1/service-categories")

    assert response.status_code == 500
    assert "internal cluster secret address" not in response.text
    assert response.json()["detail"] == "Failed to retrieve service categories due to an internal error."
