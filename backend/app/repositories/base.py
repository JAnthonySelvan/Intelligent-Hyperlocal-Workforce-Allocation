"""Shared asynchronous PyMongo repository base class, errors, and ObjectId helpers."""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

logger = logging.getLogger(__name__)


class RepositoryError(RuntimeError):
    """Base exception for data-access repository failures."""


class InvalidIdentifierError(RepositoryError, ValueError):
    """Raised when an input identifier is not a valid 24-hex MongoDB ObjectId."""

    def __init__(self, message: str, *, field_name: str = "id") -> None:
        super().__init__(message)
        self.field_name = field_name


class DuplicateKeyRepositoryError(RepositoryError):
    """Raised when a MongoDB write violates a unique index constraint."""

    def __init__(
        self,
        message: str,
        *,
        collection_name: str,
        duplicate_fields: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message)
        self.collection_name = collection_name
        self.duplicate_fields = duplicate_fields


class DatabaseOperationError(RepositoryError):
    """Raised when a PyMongo async read/write/aggregation fails unexpectedly."""

    def __init__(self, message: str, *, collection_name: str, operation: str) -> None:
        super().__init__(message)
        self.collection_name = collection_name
        self.operation = operation


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(UTC)


def to_object_id(value: str | ObjectId, *, field_name: str = "id") -> ObjectId:
    """Safely convert a 24-hex string or ObjectId into ``bson.ObjectId``."""
    if isinstance(value, ObjectId):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        if ObjectId.is_valid(cleaned):
            return ObjectId(cleaned)
    raise InvalidIdentifierError(
        f"Invalid MongoDB ObjectId for '{field_name}'.",
        field_name=field_name,
    )


def session_kwargs(session: Any | None) -> dict[str, Any]:
    """Build optional PyMongo ``session`` keyword argument dict only when provided."""
    return {"session": session} if session is not None else {}


def _extract_duplicate_fields(exc: DuplicateKeyError) -> tuple[str, ...]:
    details = getattr(exc, "details", None)
    if isinstance(details, Mapping):
        key_pattern = details.get("keyPattern")
        if isinstance(key_pattern, Mapping):
            return tuple(str(k) for k in key_pattern)
    return ()


def _translate_pymongo_error(
    exc: PyMongoError,
    *,
    collection_name: str,
    operation: str,
) -> RepositoryError:
    if isinstance(exc, DuplicateKeyError):
        fields = _extract_duplicate_fields(exc)
        fields_desc = f" ({', '.join(fields)})" if fields else ""
        logger.warning(
            "Duplicate key error in '%s' during %s%s.",
            collection_name,
            operation,
            fields_desc,
        )
        return DuplicateKeyRepositoryError(
            f"Duplicate key constraint violated in '{collection_name}'{fields_desc}.",
            collection_name=collection_name,
            duplicate_fields=fields,
        )

    logger.error(
        "MongoDB error in '%s' during %s (%s).",
        collection_name,
        operation,
        type(exc).__name__,
    )
    return DatabaseOperationError(
        f"MongoDB {operation} failed on collection '{collection_name}' ({type(exc).__name__}).",
        collection_name=collection_name,
        operation=operation,
    )


class BaseRepository:
    """Base asynchronous repository bound to a single PyMongo Async collection."""

    def __init__(self, database: Any, collection_name: str) -> None:
        if database is None:
            raise RepositoryError("Database handle cannot be None.")
        self._database = database
        self._collection_name = collection_name
        self._collection = database[collection_name]

    @property
    def database(self) -> Any:
        return self._database

    @property
    def collection_name(self) -> str:
        return self._collection_name

    @property
    def collection(self) -> Any:
        return self._collection

    async def _insert_one(
        self,
        document: Mapping[str, Any],
        *,
        session: Any | None = None,
    ) -> ObjectId:
        doc_to_insert = dict(document)
        try:
            result = await self._collection.insert_one(doc_to_insert, **session_kwargs(session))
        except PyMongoError as exc:
            raise _translate_pymongo_error(
                exc, collection_name=self._collection_name, operation="insert_one"
            ) from exc

        inserted_id = getattr(result, "inserted_id", None) or doc_to_insert.get("_id")
        if inserted_id is None:
            raise DatabaseOperationError(
                "MongoDB insert_one did not return an inserted document identifier.",
                collection_name=self._collection_name,
                operation="insert_one",
            )
        return to_object_id(inserted_id, field_name="_id")

    async def _find_one(
        self,
        filter_query: Mapping[str, Any],
        *,
        projection: Mapping[str, Any] | None = None,
        session: Any | None = None,
    ) -> dict[str, Any] | None:
        kwargs = session_kwargs(session)
        if projection is not None:
            kwargs["projection"] = dict(projection)
        try:
            doc = await self._collection.find_one(dict(filter_query), **kwargs)
        except PyMongoError as exc:
            raise _translate_pymongo_error(
                exc, collection_name=self._collection_name, operation="find_one"
            ) from exc
        return dict(doc) if doc is not None else None

    async def _find_many(
        self,
        filter_query: Mapping[str, Any],
        *,
        projection: Mapping[str, Any] | None = None,
        sort: Sequence[tuple[str, int]] | None = None,
        skip: int = 0,
        limit: int = 50,
        session: Any | None = None,
    ) -> list[dict[str, Any]]:
        if skip < 0:
            raise ValueError("skip must be >= 0.")
        if limit < 1 or limit > 200:
            raise ValueError("limit must be between 1 and 200.")
        kwargs = session_kwargs(session)
        if projection is not None:
            kwargs["projection"] = dict(projection)
        try:
            cursor = self._collection.find(dict(filter_query), **kwargs)
            if sort:
                cursor = cursor.sort(list(sort))
            if skip > 0:
                cursor = cursor.skip(skip)
            cursor = cursor.limit(limit)
            docs = await cursor.to_list(length=limit)
        except PyMongoError as exc:
            raise _translate_pymongo_error(
                exc, collection_name=self._collection_name, operation="find"
            ) from exc
        return [dict(doc) for doc in docs]

    async def _find_one_and_update(
        self,
        filter_query: Mapping[str, Any],
        update_doc: Mapping[str, Any],
        *,
        projection: Mapping[str, Any] | None = None,
        session: Any | None = None,
    ) -> dict[str, Any] | None:
        kwargs: dict[str, Any] = {
            "return_document": ReturnDocument.AFTER,
            **session_kwargs(session),
        }
        if projection is not None:
            kwargs["projection"] = dict(projection)
        try:
            doc = await self._collection.find_one_and_update(
                dict(filter_query),
                dict(update_doc),
                **kwargs,
            )
        except PyMongoError as exc:
            raise _translate_pymongo_error(
                exc, collection_name=self._collection_name, operation="find_one_and_update"
            ) from exc
        return dict(doc) if doc is not None else None

    async def _aggregate(
        self,
        pipeline: Sequence[Mapping[str, Any]],
        *,
        limit: int = 50,
        session: Any | None = None,
    ) -> list[dict[str, Any]]:
        if limit < 1 or limit > 200:
            raise ValueError("limit must be between 1 and 200.")
        try:
            cursor = await self._collection.aggregate(list(pipeline), **session_kwargs(session))
            docs = await cursor.to_list(length=limit)
        except PyMongoError as exc:
            raise _translate_pymongo_error(
                exc, collection_name=self._collection_name, operation="aggregate"
            ) from exc
        return [dict(doc) for doc in docs]

    async def _delete_one(
        self,
        filter_query: Mapping[str, Any],
        *,
        session: Any | None = None,
    ) -> int:
        try:
            result = await self._collection.delete_one(
                dict(filter_query), **session_kwargs(session)
            )
        except PyMongoError as exc:
            raise _translate_pymongo_error(
                exc, collection_name=self._collection_name, operation="delete_one"
            ) from exc
        return int(getattr(result, "deleted_count", 0))

    async def _count_documents(
        self,
        filter_query: Mapping[str, Any] | None = None,
        *,
        session: Any | None = None,
    ) -> int:
        try:
            count = await self._collection.count_documents(
                dict(filter_query or {}), **session_kwargs(session)
            )
        except PyMongoError as exc:
            raise _translate_pymongo_error(
                exc, collection_name=self._collection_name, operation="count_documents"
            ) from exc
        return int(count)
