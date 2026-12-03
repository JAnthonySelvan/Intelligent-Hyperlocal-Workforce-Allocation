"""Idempotent MongoDB collection and index initialization utilities.

Implements all 12 collections and 35 indexes specified in Section 7 of
``docs/BACKEND_STEP_3_MONGODB_SCHEMA_DESIGN.md`` using PyMongo Async API.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from pymongo import ASCENDING, DESCENDING, GEOSPHERE, AsyncMongoClient, IndexModel
from pymongo.errors import CollectionInvalid, OperationFailure

from ..core.config import Settings, get_cached_settings
from .connection import MongoDatabaseManager, redact_mongodb_uri

logger = logging.getLogger(__name__)

_ACTIVE_BOOKING_STATUSES: tuple[str, ...] = (
    "pending_acceptance",
    "accepted",
    "in_progress",
    "completed",
)


class DatabaseInitializationError(RuntimeError):
    """Raised when collection creation or index synchronization fails."""

    def __init__(self, message: str, *, collection_name: str | None = None) -> None:
        super().__init__(message)
        self.collection_name = collection_name


@dataclass(frozen=True)
class IndexSpec:
    """Declarative immutable specification for a MongoDB collection index."""

    name: str
    keys: tuple[tuple[str, int | str], ...]
    unique: bool = False
    partial_filter_expression: Mapping[str, Any] | None = None
    expire_after_seconds: int | None = None

    def to_index_model(self) -> IndexModel:
        """Convert this declarative spec into a PyMongo ``IndexModel`` instance."""
        kwargs: dict[str, Any] = {"name": self.name}
        if self.unique:
            kwargs["unique"] = True
        if self.partial_filter_expression is not None:
            kwargs["partialFilterExpression"] = dict(self.partial_filter_expression)
        if self.expire_after_seconds is not None:
            kwargs["expireAfterSeconds"] = self.expire_after_seconds
        return IndexModel(list(self.keys), **kwargs)


@dataclass(frozen=True)
class DatabaseInitializationResult:
    """Summary of idempotent collection and index initialization results."""

    database_name: str | None
    created_collections: tuple[str, ...]
    existing_collections: tuple[str, ...]
    indexes_by_collection: dict[str, tuple[str, ...]]
    total_collections: int
    total_indexes: int


INDEX_SPECS_BY_COLLECTION: dict[str, tuple[IndexSpec, ...]] = {
    "users": (
        # OPEN-1 finalized: global unique email index keeps soft-deleted emails reserved
        IndexSpec(
            name="uq_users_email",
            keys=(("email", ASCENDING),),
            unique=True,
        ),
        IndexSpec(
            name="uq_users_phone_partial",
            keys=(("phone", ASCENDING),),
            unique=True,
            partial_filter_expression={"phone": {"$type": "string"}},
        ),
        IndexSpec(
            name="idx_users_role_account_status",
            keys=(("role", ASCENDING), ("account_status", ASCENDING)),
        ),
    ),
    "service_provider_profiles": (
        IndexSpec(
            name="uq_provider_profiles_user_id",
            keys=(("user_id", ASCENDING),),
            unique=True,
        ),
        IndexSpec(
            name="geo_provider_profiles_location_2dsphere",
            keys=(("location", GEOSPHERE),),
        ),
        IndexSpec(
            name="idx_provider_profiles_discovery",
            keys=(
                ("category_keys", ASCENDING),
                ("is_available", ASCENDING),
                ("verification_status", ASCENDING),
                ("is_deleted", ASCENDING),
            ),
        ),
        IndexSpec(
            name="idx_provider_profiles_skills",
            keys=(("skills", ASCENDING),),
        ),
    ),
    "helper_profiles": (
        IndexSpec(
            name="uq_helper_profiles_user_id",
            keys=(("user_id", ASCENDING),),
            unique=True,
        ),
        IndexSpec(
            name="geo_helper_profiles_location_2dsphere",
            keys=(("location", GEOSPHERE),),
        ),
        IndexSpec(
            name="idx_helper_profiles_discovery",
            keys=(
                ("skill_keys", ASCENDING),
                ("is_available", ASCENDING),
                ("verification_status", ASCENDING),
                ("is_deleted", ASCENDING),
            ),
        ),
    ),
    "service_categories": (
        IndexSpec(
            name="uq_service_categories_canonical_key",
            keys=(("canonical_key", ASCENDING),),
            unique=True,
        ),
        IndexSpec(
            name="idx_service_categories_worker_type_active",
            keys=(("worker_type", ASCENDING), ("is_active", ASCENDING)),
        ),
    ),
    "service_requests": (
        IndexSpec(
            name="idx_service_requests_requester_status_created",
            keys=(("requester_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)),
        ),
        IndexSpec(
            name="geo_service_requests_location_2dsphere",
            keys=(("location", GEOSPHERE),),
        ),
    ),
    "bookings": (
        IndexSpec(
            name="uq_bookings_booking_code",
            keys=(("booking_code", ASCENDING),),
            unique=True,
        ),
        IndexSpec(
            name="uq_bookings_active_c2p_service_request",
            keys=(("service_request_id", ASCENDING),),
            unique=True,
            partial_filter_expression={
                "workflow_type": "customer_to_provider",
                "service_request_id": {"$type": "objectId"},
                "status": {"$in": list(_ACTIVE_BOOKING_STATUSES)},
            },
        ),
        IndexSpec(
            name="uq_bookings_active_helper_assignment",
            keys=(("helper_requirement_id", ASCENDING), ("worker_id", ASCENDING)),
            unique=True,
            partial_filter_expression={
                "helper_requirement_id": {"$type": "objectId"},
                "status": {"$in": list(_ACTIVE_BOOKING_STATUSES)},
            },
        ),
        IndexSpec(
            name="uq_bookings_requester_idempotency_key",
            keys=(("requester_id", ASCENDING), ("idempotency_key", ASCENDING)),
            unique=True,
            partial_filter_expression={"idempotency_key": {"$type": "string"}},
        ),
        IndexSpec(
            name="idx_bookings_worker_status_schedule",
            keys=(
                ("worker_id", ASCENDING),
                ("status", ASCENDING),
                ("scheduled_start", ASCENDING),
                ("scheduled_end", ASCENDING),
            ),
        ),
        IndexSpec(
            name="idx_bookings_requester_status_created",
            keys=(("requester_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)),
        ),
        IndexSpec(
            name="idx_bookings_helper_requirement_status",
            keys=(("helper_requirement_id", ASCENDING), ("status", ASCENDING)),
            partial_filter_expression={"helper_requirement_id": {"$type": "objectId"}},
        ),
    ),
    "helper_requirements": (
        IndexSpec(
            name="geo_helper_requirements_location_2dsphere",
            keys=(("location", GEOSPHERE),),
        ),
        IndexSpec(
            name="idx_helper_requirements_open_feed",
            keys=(
                ("status", ASCENDING),
                ("workflow_type", ASCENDING),
                ("required_skill_key", ASCENDING),
                ("scheduled_start", ASCENDING),
            ),
        ),
        IndexSpec(
            name="idx_helper_requirements_requester_status_created",
            keys=(("requester_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)),
        ),
    ),
    "helper_applications": (
        IndexSpec(
            name="uq_helper_applications_requirement_helper",
            keys=(("requirement_id", ASCENDING), ("helper_id", ASCENDING)),
            unique=True,
        ),
        IndexSpec(
            name="idx_helper_applications_helper_status_created",
            keys=(("helper_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)),
        ),
        IndexSpec(
            name="idx_helper_applications_requirement_status_created",
            keys=(("requirement_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)),
        ),
    ),
    "reviews": (
        # Approved uniqueness constraint: one review per booking per reviewer
        IndexSpec(
            name="uq_reviews_booking_reviewer",
            keys=(("booking_id", ASCENDING), ("reviewer_id", ASCENDING)),
            unique=True,
        ),
        IndexSpec(
            name="idx_reviews_reviewee_visible_created",
            keys=(("reviewee_id", ASCENDING), ("is_visible", ASCENDING), ("created_at", DESCENDING)),
        ),
        IndexSpec(
            name="idx_reviews_cf_interaction",
            keys=(
                ("reviewer_id", ASCENDING),
                ("reviewee_id", ASCENDING),
                ("canonical_category_key", ASCENDING),
            ),
        ),
    ),
    "notifications": (
        IndexSpec(
            name="idx_notifications_recipient_read_created",
            keys=(("recipient_id", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)),
        ),
        IndexSpec(
            name="ttl_notifications_expires_at",
            keys=(("expires_at", ASCENDING),),
            expire_after_seconds=0,
        ),
    ),
    "conversations": (
        IndexSpec(
            name="idx_conversations_participants_last_message",
            keys=(("participant_ids", ASCENDING), ("last_message_at", DESCENDING)),
        ),
        IndexSpec(
            name="uq_conversations_booking_id_partial",
            keys=(("booking_id", ASCENDING),),
            unique=True,
            partial_filter_expression={"booking_id": {"$type": "objectId"}},
        ),
    ),
    "messages": (
        IndexSpec(
            name="idx_messages_conversation_created",
            keys=(("conversation_id", ASCENDING), ("created_at", ASCENDING)),
        ),
    ),
}

COLLECTION_NAMES: tuple[str, ...] = tuple(INDEX_SPECS_BY_COLLECTION.keys())


def get_collection_index_models(collection_name: str) -> list[IndexModel]:
    """Build fresh PyMongo ``IndexModel`` objects for a canonical collection name."""
    specs = INDEX_SPECS_BY_COLLECTION.get(collection_name)
    if specs is None:
        raise ValueError(f"Unknown collection '{collection_name}'.")
    return [spec.to_index_model() for spec in specs]


def _is_collection_already_exists_error(exc: Exception) -> bool:
    if isinstance(exc, OperationFailure) and getattr(exc, "code", None) == 48:
        return True
    if isinstance(exc, CollectionInvalid) and "already exists" in str(exc).lower():
        return True
    return False


async def _ensure_collection_exists(
    database: Any,
    collection_name: str,
    existing_set: set[str],
) -> bool:
    """Create a missing collection idempotently, returning True if newly created."""
    if collection_name in existing_set:
        return False
    try:
        await database.create_collection(collection_name)
        existing_set.add(collection_name)
        return True
    except Exception as exc:
        if _is_collection_already_exists_error(exc):
            existing_set.add(collection_name)
            return False
        logger.error(
            "Failed to create MongoDB collection '%s' (%s): %s",
            collection_name,
            type(exc).__name__,
            exc,
        )
        raise DatabaseInitializationError(
            f"Failed to create collection '{collection_name}': {type(exc).__name__}: {exc}",
            collection_name=collection_name,
        ) from exc


async def ensure_collections_and_indexes(database: Any) -> DatabaseInitializationResult:
    """Idempotently create all 12 approved collections and 35 indexes without seeding data."""
    if database is None:
        raise DatabaseInitializationError("MongoDB database handle cannot be None.")

    db_name = getattr(database, "name", None)
    try:
        existing_names = set(await database.list_collection_names())
    except Exception as exc:
        logger.error("Failed to list existing MongoDB collections (%s): %s", type(exc).__name__, exc)
        raise DatabaseInitializationError(
            f"Failed to list existing MongoDB collections: {type(exc).__name__}: {exc}"
        ) from exc

    created_collections: list[str] = []
    existing_collections: list[str] = []
    indexes_by_collection: dict[str, tuple[str, ...]] = {}
    total_indexes = 0

    for collection_name in COLLECTION_NAMES:
        was_created = await _ensure_collection_exists(database, collection_name, existing_names)
        if was_created:
            created_collections.append(collection_name)
        else:
            existing_collections.append(collection_name)

        index_models = get_collection_index_models(collection_name)
        try:
            applied_names = await database[collection_name].create_indexes(index_models)
        except Exception as exc:
            logger.error(
                "Failed to synchronize indexes for collection '%s' (%s): %s",
                collection_name,
                type(exc).__name__,
                exc,
            )
            raise DatabaseInitializationError(
                f"Failed to create indexes for collection '{collection_name}': {type(exc).__name__}: {exc}",
                collection_name=collection_name,
            ) from exc

        normalized_names = tuple(str(name) for name in applied_names)
        indexes_by_collection[collection_name] = normalized_names
        total_indexes += len(index_models)

    logger.info(
        "Initialized MongoDB schema on '%s' (created=%d, existing=%d, indexes=%d).",
        db_name or "<database>",
        len(created_collections),
        len(existing_collections),
        total_indexes,
    )
    return DatabaseInitializationResult(
        database_name=str(db_name) if db_name is not None else None,
        created_collections=tuple(created_collections),
        existing_collections=tuple(existing_collections),
        indexes_by_collection=indexes_by_collection,
        total_collections=len(COLLECTION_NAMES),
        total_indexes=total_indexes,
    )


async def initialize_configured_database(
    settings: Settings | None = None,
    *,
    client_factory: Callable[..., Any] = AsyncMongoClient,
) -> DatabaseInitializationResult:
    """Connect to the configured non-production database and apply collections and indexes."""
    app_settings = settings or get_cached_settings()
    if app_settings.app_env == "production":
        raise DatabaseInitializationError(
            "Refusing to run database collection/index initialization when app_env is 'production'."
        )

    manager = MongoDatabaseManager(
        uri=app_settings.mongodb_uri,
        database_name=app_settings.mongodb_database,
        server_selection_timeout_ms=app_settings.mongodb_server_selection_timeout_ms,
        client_factory=client_factory,
    )
    safe_uri = redact_mongodb_uri(app_settings.mongodb_uri)
    try:
        connected = await manager.connect()
        if not connected:
            raise DatabaseInitializationError(
                f"Unable to connect to MongoDB database '{app_settings.mongodb_database}' ({safe_uri})."
            )
        return await ensure_collections_and_indexes(manager.database)
    finally:
        await manager.close()


if __name__ == "__main__":
    result = asyncio.run(initialize_configured_database())
    print(
        f"Initialized database '{result.database_name}': "
        f"created={len(result.created_collections)}, "
        f"existing={len(result.existing_collections)}, "
        f"total_indexes={result.total_indexes}"
    )
