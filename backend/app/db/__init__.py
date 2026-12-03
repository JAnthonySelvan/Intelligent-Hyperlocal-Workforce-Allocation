"""Database package exporting the async MongoDB connection manager and index setup."""

from .connection import MongoDatabaseManager, get_database, get_mongo_manager
from .indexes import (
    COLLECTION_NAMES,
    DatabaseInitializationError,
    DatabaseInitializationResult,
    INDEX_SPECS_BY_COLLECTION,
    IndexSpec,
    ensure_collections_and_indexes,
    get_collection_index_models,
    initialize_configured_database,
)

__all__ = [
    "COLLECTION_NAMES",
    "DatabaseInitializationError",
    "DatabaseInitializationResult",
    "INDEX_SPECS_BY_COLLECTION",
    "IndexSpec",
    "MongoDatabaseManager",
    "ensure_collections_and_indexes",
    "get_collection_index_models",
    "get_database",
    "get_mongo_manager",
    "initialize_configured_database",
]
