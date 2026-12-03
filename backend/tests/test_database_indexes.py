"""Unit tests for MongoDB collection and index initialization specifications.

All tests run purely against in-memory/mocked PyMongo async database handles
and never perform destructive operations against a live MongoDB cluster.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from pymongo import ASCENDING, DESCENDING, GEOSPHERE, IndexModel
from pymongo.errors import CollectionInvalid, ConnectionFailure, OperationFailure

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import backend.app.db as db_pkg
from backend.app.core.config import Settings
from backend.app.db.indexes import (
    COLLECTION_NAMES,
    DatabaseInitializationError,
    INDEX_SPECS_BY_COLLECTION,
    ensure_collections_and_indexes,
    get_collection_index_models,
    initialize_configured_database,
)


class _InMemoryAsyncCollection:
    """Mock async PyMongo collection enforcing MongoDB-like idempotent index registration."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.indexes_by_name: dict[str, dict[str, Any]] = {
            "_id_": {"name": "_id_", "key": {"_id": 1}}
        }
        self.create_indexes_calls: list[list[dict[str, Any]]] = []
        self.insert_one = AsyncMock(side_effect=AssertionError("Dummy data insertion is forbidden"))
        self.insert_many = AsyncMock(side_effect=AssertionError("Dummy data insertion is forbidden"))
        self.documents_count = 0

    async def create_indexes(self, models: list[IndexModel]) -> list[str]:
        docs = [dict(model.document) for model in models]
        self.create_indexes_calls.append(docs)
        names: list[str] = []
        for doc in docs:
            idx_name = doc["name"]
            existing = self.indexes_by_name.get(idx_name)
            if existing is not None:
                # Re-creating the exact same index definition is a safe idempotent no-op
                if existing != doc:
                    raise OperationFailure(
                        f"Index already exists with different options: {idx_name}",
                        code=85,
                    )
            else:
                self.indexes_by_name[idx_name] = doc
            names.append(idx_name)
        return names


class _InMemoryAsyncDatabase:
    """Mock async PyMongo database tracking collections and created indexes."""

    def __init__(self, name: str = "hyperlocal_workforce_test") -> None:
        self.name = name
        self._collections: dict[str, _InMemoryAsyncCollection] = {}
        self.create_collection_calls: list[str] = []

    async def list_collection_names(self) -> list[str]:
        return list(self._collections.keys())

    async def create_collection(self, name: str) -> _InMemoryAsyncCollection:
        self.create_collection_calls.append(name)
        if name in self._collections:
            raise CollectionInvalid(f"collection {name} already exists")
        col = _InMemoryAsyncCollection(name)
        self._collections[name] = col
        return col

    def __getitem__(self, name: str) -> _InMemoryAsyncCollection:
        if name not in self._collections:
            self._collections[name] = _InMemoryAsyncCollection(name)
        return self._collections[name]


def test_all_collections_and_exact_index_specs_match_approved_design() -> None:
    expected_collections = (
        "users",
        "service_provider_profiles",
        "helper_profiles",
        "service_categories",
        "service_requests",
        "bookings",
        "helper_requirements",
        "helper_applications",
        "reviews",
        "notifications",
        "conversations",
        "messages",
    )
    assert COLLECTION_NAMES == expected_collections
    assert len(COLLECTION_NAMES) == 12

    expected_counts = {
        "users": 3,
        "service_provider_profiles": 4,
        "helper_profiles": 3,
        "service_categories": 2,
        "service_requests": 2,
        "bookings": 7,
        "helper_requirements": 3,
        "helper_applications": 3,
        "reviews": 3,
        "notifications": 2,
        "conversations": 2,
        "messages": 1,
    }
    assert sum(expected_counts.values()) == 35

    docs_by_collection: dict[str, list[dict[str, Any]]] = {}
    all_names: list[str] = []
    for col_name, expected_count in expected_counts.items():
        models = get_collection_index_models(col_name)
        assert len(models) == expected_count
        assert len(INDEX_SPECS_BY_COLLECTION[col_name]) == expected_count
        docs = [dict(m.document) for m in models]
        docs_by_collection[col_name] = docs
        all_names.extend(doc["name"] for doc in docs)

    assert len(all_names) == 35
    assert len(set(all_names)) == 35

    # Exact verification of key order, uniqueness, partial filters, 2dsphere, and TTL per collection
    def _simplify(doc: dict[str, Any]) -> tuple[Any, ...]:
        return (
            list(doc["key"].items()),
            bool(doc.get("unique", False)),
            doc.get("partialFilterExpression"),
            doc.get("expireAfterSeconds"),
            doc.get("sparse", False),
        )

    assert [_simplify(d) for d in docs_by_collection["users"]] == [
        # Global unique email index (OPEN-1 finalized: no partialFilterExpression)
        ([("email", ASCENDING)], True, None, None, False),
        ([("phone", ASCENDING)], True, {"phone": {"$type": "string"}}, None, False),
        ([("role", ASCENDING), ("account_status", ASCENDING)], False, None, None, False),
    ]

    assert [_simplify(d) for d in docs_by_collection["service_provider_profiles"]] == [
        ([("user_id", ASCENDING)], True, None, None, False),
        ([("location", GEOSPHERE)], False, None, None, False),
        (
            [
                ("category_keys", ASCENDING),
                ("is_available", ASCENDING),
                ("verification_status", ASCENDING),
                ("is_deleted", ASCENDING),
            ],
            False,
            None,
            None,
            False,
        ),
        ([("skills", ASCENDING)], False, None, None, False),
    ]

    assert [_simplify(d) for d in docs_by_collection["helper_profiles"]] == [
        ([("user_id", ASCENDING)], True, None, None, False),
        ([("location", GEOSPHERE)], False, None, None, False),
        (
            [
                ("skill_keys", ASCENDING),
                ("is_available", ASCENDING),
                ("verification_status", ASCENDING),
                ("is_deleted", ASCENDING),
            ],
            False,
            None,
            None,
            False,
        ),
    ]

    assert [_simplify(d) for d in docs_by_collection["service_categories"]] == [
        ([("canonical_key", ASCENDING)], True, None, None, False),
        ([("worker_type", ASCENDING), ("is_active", ASCENDING)], False, None, None, False),
    ]

    assert [_simplify(d) for d in docs_by_collection["service_requests"]] == [
        (
            [("requester_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
            False,
            None,
            None,
            False,
        ),
        ([("location", GEOSPHERE)], False, None, None, False),
    ]

    active_statuses = ["pending_acceptance", "accepted", "in_progress", "completed"]
    assert [_simplify(d) for d in docs_by_collection["bookings"]] == [
        ([("booking_code", ASCENDING)], True, None, None, False),
        (
            [("service_request_id", ASCENDING)],
            True,
            {
                "workflow_type": "customer_to_provider",
                "service_request_id": {"$type": "objectId"},
                "status": {"$in": active_statuses},
            },
            None,
            False,
        ),
        (
            [("helper_requirement_id", ASCENDING), ("worker_id", ASCENDING)],
            True,
            {
                "helper_requirement_id": {"$type": "objectId"},
                "status": {"$in": active_statuses},
            },
            None,
            False,
        ),
        (
            [("requester_id", ASCENDING), ("idempotency_key", ASCENDING)],
            True,
            {"idempotency_key": {"$type": "string"}},
            None,
            False,
        ),
        (
            [
                ("worker_id", ASCENDING),
                ("status", ASCENDING),
                ("scheduled_start", ASCENDING),
                ("scheduled_end", ASCENDING),
            ],
            False,
            None,
            None,
            False,
        ),
        (
            [("requester_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
            False,
            None,
            None,
            False,
        ),
        (
            [("helper_requirement_id", ASCENDING), ("status", ASCENDING)],
            False,
            {"helper_requirement_id": {"$type": "objectId"}},
            None,
            False,
        ),
    ]

    assert [_simplify(d) for d in docs_by_collection["helper_requirements"]] == [
        ([("location", GEOSPHERE)], False, None, None, False),
        (
            [
                ("status", ASCENDING),
                ("workflow_type", ASCENDING),
                ("required_skill_key", ASCENDING),
                ("scheduled_start", ASCENDING),
            ],
            False,
            None,
            None,
            False,
        ),
        (
            [("requester_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
            False,
            None,
            None,
            False,
        ),
    ]

    assert [_simplify(d) for d in docs_by_collection["helper_applications"]] == [
        ([("requirement_id", ASCENDING), ("helper_id", ASCENDING)], True, None, None, False),
        (
            [("helper_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
            False,
            None,
            None,
            False,
        ),
        (
            [("requirement_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
            False,
            None,
            None,
            False,
        ),
    ]

    assert [_simplify(d) for d in docs_by_collection["reviews"]] == [
        # Approved uniqueness constraint: one review per (booking_id, reviewer_id)
        ([("booking_id", ASCENDING), ("reviewer_id", ASCENDING)], True, None, None, False),
        (
            [("reviewee_id", ASCENDING), ("is_visible", ASCENDING), ("created_at", DESCENDING)],
            False,
            None,
            None,
            False,
        ),
        (
            [
                ("reviewer_id", ASCENDING),
                ("reviewee_id", ASCENDING),
                ("canonical_category_key", ASCENDING),
            ],
            False,
            None,
            None,
            False,
        ),
    ]

    assert [_simplify(d) for d in docs_by_collection["notifications"]] == [
        (
            [("recipient_id", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)],
            False,
            None,
            None,
            False,
        ),
        ([("expires_at", ASCENDING)], False, None, 0, False),
    ]

    assert [_simplify(d) for d in docs_by_collection["conversations"]] == [
        ([("participant_ids", ASCENDING), ("last_message_at", DESCENDING)], False, None, None, False),
        (
            [("booking_id", ASCENDING)],
            True,
            {"booking_id": {"$type": "objectId"}},
            None,
            False,
        ),
    ]

    assert [_simplify(d) for d in docs_by_collection["messages"]] == [
        ([("conversation_id", ASCENDING), ("created_at", ASCENDING)], False, None, None, False),
    ]

    with pytest.raises(ValueError):
        get_collection_index_models("nonexistent_collection")


def test_idempotent_collection_and_index_creation_and_no_dummy_data() -> None:
    db = _InMemoryAsyncDatabase("hyperlocal_workforce")

    async def scenario() -> None:
        first = await ensure_collections_and_indexes(db)
        assert first.database_name == "hyperlocal_workforce"
        assert first.created_collections == COLLECTION_NAMES
        assert first.existing_collections == ()
        assert first.total_collections == 12
        assert first.total_indexes == 35
        assert db.create_collection_calls == list(COLLECTION_NAMES)

        # No dummy data inserted anywhere
        for col_name in COLLECTION_NAMES:
            assert db[col_name].documents_count == 0
            db[col_name].insert_one.assert_not_called()
            db[col_name].insert_many.assert_not_called()
            expected_len = len(INDEX_SPECS_BY_COLLECTION[col_name])
            # Stored indexes = _id_ + expected collection indexes
            assert len(db[col_name].indexes_by_name) == expected_len + 1

        # Re-running initialization must not re-create collections or duplicate indexes
        second = await ensure_collections_and_indexes(db)
        assert second.created_collections == ()
        assert second.existing_collections == COLLECTION_NAMES
        assert second.total_collections == 12
        assert second.total_indexes == 35
        assert db.create_collection_calls == list(COLLECTION_NAMES)
        for col_name in COLLECTION_NAMES:
            expected_len = len(INDEX_SPECS_BY_COLLECTION[col_name])
            assert len(db[col_name].indexes_by_name) == expected_len + 1

    asyncio.run(scenario())


def test_concurrent_collection_exists_errors_are_handled_idempotently() -> None:
    db = MagicMock()
    db.name = "hyperlocal_workforce"
    db.list_collection_names = AsyncMock(return_value=[])

    created_cols: dict[str, _InMemoryAsyncCollection] = {}

    async def race_create(name: str) -> Any:
        if name == "users":
            # Simulate NamespaceExists (code 48) from concurrent worker
            raise OperationFailure("collection already exists", code=48)
        if name == "reviews":
            raise CollectionInvalid("collection reviews already exists")
        col = _InMemoryAsyncCollection(name)
        created_cols[name] = col
        return col

    def get_col(name: str) -> _InMemoryAsyncCollection:
        return created_cols.setdefault(name, _InMemoryAsyncCollection(name))

    db.create_collection = AsyncMock(side_effect=race_create)
    db.__getitem__ = MagicMock(side_effect=get_col)

    result = asyncio.run(ensure_collections_and_indexes(db))
    assert "users" in result.existing_collections
    assert "reviews" in result.existing_collections
    assert result.total_indexes == 35


def test_initialization_failures_raise_clear_errors_without_swallowing() -> None:
    # 1. None database handle rejected
    with pytest.raises(DatabaseInitializationError):
        asyncio.run(ensure_collections_and_indexes(None))

    # 2. Failure listing collections
    bad_list_db = MagicMock()
    bad_list_db.name = "hyperlocal_workforce"
    bad_list_db.list_collection_names = AsyncMock(side_effect=ConnectionFailure("Atlas unreachable"))
    with pytest.raises(DatabaseInitializationError, match="list existing MongoDB collections"):
        asyncio.run(ensure_collections_and_indexes(bad_list_db))

    # 3. Failure creating collection (non-48 error must propagate as DatabaseInitializationError)
    bad_create_db = MagicMock()
    bad_create_db.name = "hyperlocal_workforce"
    bad_create_db.list_collection_names = AsyncMock(return_value=[])
    bad_create_db.create_collection = AsyncMock(
        side_effect=OperationFailure("not authorized to execute command create", code=13)
    )
    with pytest.raises(DatabaseInitializationError, match="Failed to create collection 'users'") as exc_info:
        asyncio.run(ensure_collections_and_indexes(bad_create_db))
    assert exc_info.value.collection_name == "users"

    # 4. Failure creating index on a specific collection
    bad_idx_db = _InMemoryAsyncDatabase("hyperlocal_workforce")
    failing_reviews_col = _InMemoryAsyncCollection("reviews")
    failing_reviews_col.create_indexes = AsyncMock(  # type: ignore[method-assign]
        side_effect=OperationFailure("IndexOptionsConflict on booking_id_1_reviewer_id_1", code=85)
    )
    bad_idx_db._collections["reviews"] = failing_reviews_col
    with pytest.raises(DatabaseInitializationError, match="reviews") as idx_exc:
        asyncio.run(ensure_collections_and_indexes(bad_idx_db))
    assert idx_exc.value.collection_name == "reviews"


def test_initialize_configured_database_guards_production_and_masks_credentials() -> None:
    called = False

    def should_not_connect(*args: Any, **kwargs: Any) -> Any:
        nonlocal called
        called = True
        raise AssertionError("Should never connect in production mode")

    prod_settings = Settings(
        app_env="production",
        mongodb_uri="mongodb+srv://prod_user:prod_secret@prod.example.mongodb.net/",
        mongodb_database="hyperlocal_workforce_prod",
    )
    with pytest.raises(DatabaseInitializationError, match="production"):
        asyncio.run(
            initialize_configured_database(prod_settings, client_factory=should_not_connect)
        )
    assert called is False

    # Connection failure must raise DatabaseInitializationError and redact URI credentials
    failing_client = MagicMock()
    failing_client.admin = MagicMock(command=AsyncMock(side_effect=ConnectionFailure("timeout")))
    failing_client.close = AsyncMock(return_value=None)
    dev_settings = Settings(
        app_env="development",
        mongodb_uri="mongodb+srv://dev_user:super_secret_pw@dev.example.mongodb.net/",
        mongodb_database="hyperlocal_workforce",
    )
    with pytest.raises(DatabaseInitializationError) as conn_exc:
        asyncio.run(
            initialize_configured_database(dev_settings, client_factory=lambda *a, **kw: failing_client)
        )
    assert "super_secret_pw" not in str(conn_exc.value)
    assert "dev_user" not in str(conn_exc.value)
    failing_client.close.assert_awaited_once()

    # Successful run in development uses AsyncMongoClient wrapper cleanly and closes client
    fake_db = _InMemoryAsyncDatabase("hyperlocal_workforce")
    ok_client = MagicMock()
    ok_client.admin = MagicMock(command=AsyncMock(return_value={"ok": 1.0}))
    ok_client.__getitem__ = MagicMock(return_value=fake_db)
    ok_client.close = AsyncMock(return_value=None)

    result = asyncio.run(
        initialize_configured_database(dev_settings, client_factory=lambda *a, **kw: ok_client)
    )
    assert result.total_collections == 12
    assert result.total_indexes == 35
    ok_client.close.assert_awaited_once()

    # Verify package exports and separation from main.py
    for symbol in (
        "COLLECTION_NAMES",
        "DatabaseInitializationError",
        "DatabaseInitializationResult",
        "INDEX_SPECS_BY_COLLECTION",
        "ensure_collections_and_indexes",
        "get_collection_index_models",
        "initialize_configured_database",
    ):
        assert symbol in db_pkg.__all__
        assert hasattr(db_pkg, symbol)

    main_source = (REPO_ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
    assert "create_indexes" not in main_source
    assert "ensure_collections_and_indexes" not in main_source
