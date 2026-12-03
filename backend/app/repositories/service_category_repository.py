"""Asynchronous repository for ``service_categories`` taxonomy records."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from pymongo import ASCENDING

from ..schemas.service_category import (
    ServiceCategoryCreateRequest,
    ServiceCategoryResponse,
    ServiceCategoryUpdateRequest,
    ServiceCategoryWorkerType,
)
from ..schemas.service_request import WorkflowType
from .base import BaseRepository, to_object_id, utc_now


def _normalize_canonical_key_lookup(canonical_key: str) -> str:
    if not isinstance(canonical_key, str):
        raise ValueError("canonical_key must be a string.")
    cleaned = canonical_key.strip()
    if not cleaned:
        raise ValueError("canonical_key cannot be empty.")
    return cleaned


class ServiceCategoryRepository(BaseRepository):
    """Async data access repository for the ``service_categories`` collection."""

    def __init__(self, database: Any) -> None:
        super().__init__(database, "service_categories")

    async def create_category(
        self,
        payload: ServiceCategoryCreateRequest,
        *,
        session: Any | None = None,
    ) -> ServiceCategoryResponse:
        """Insert a canonical category document into ``service_categories``."""
        now = utc_now()
        doc: dict[str, Any] = {
            **payload.model_dump(),
            "created_at": now,
            "updated_at": now,
        }
        inserted_id = await self._insert_one(doc, session=session)
        doc["_id"] = inserted_id
        return ServiceCategoryResponse.model_validate(doc)

    async def find_by_id(
        self,
        category_id: str | ObjectId,
        *,
        session: Any | None = None,
    ) -> ServiceCategoryResponse | None:
        """Fetch a service category document by ObjectId."""
        oid = to_object_id(category_id, field_name="category_id")
        doc = await self._find_one({"_id": oid}, session=session)
        return ServiceCategoryResponse.model_validate(doc) if doc is not None else None

    async def find_by_canonical_key(
        self,
        canonical_key: str,
        *,
        active_only: bool = False,
        session: Any | None = None,
    ) -> ServiceCategoryResponse | None:
        """Fetch a service category by its unique ``canonical_key``."""
        cleaned_key = _normalize_canonical_key_lookup(canonical_key)
        query: dict[str, Any] = {"canonical_key": cleaned_key}
        if active_only:
            query["is_active"] = True
        doc = await self._find_one(query, session=session)
        return ServiceCategoryResponse.model_validate(doc) if doc is not None else None

    async def list_categories(
        self,
        *,
        worker_type: ServiceCategoryWorkerType | None = None,
        is_active: bool | None = None,
        workflow_type: WorkflowType | None = None,
        limit: int = 100,
        session: Any | None = None,
    ) -> list[ServiceCategoryResponse]:
        """List service categories optionally filtered by worker type, status, or workflow."""
        query: dict[str, Any] = {}
        if worker_type is not None:
            query["worker_type"] = worker_type
        if is_active is not None:
            query["is_active"] = is_active
        if workflow_type is not None:
            query["supported_workflows"] = workflow_type

        docs = await self._find_many(
            query,
            sort=[("worker_type", ASCENDING), ("display_name", ASCENDING)],
            limit=limit,
            session=session,
        )
        return [ServiceCategoryResponse.model_validate(doc) for doc in docs]

    async def list_active_by_worker_type(
        self,
        worker_type: ServiceCategoryWorkerType,
        *,
        workflow_type: WorkflowType | None = None,
        session: Any | None = None,
    ) -> list[ServiceCategoryResponse]:
        """List active categories for ``worker_type`` using the ``(worker_type, is_active)`` index."""
        return await self.list_categories(
            worker_type=worker_type,
            is_active=True,
            workflow_type=workflow_type,
            session=session,
        )

    async def update_category(
        self,
        canonical_key: str,
        update: ServiceCategoryUpdateRequest,
        *,
        session: Any | None = None,
    ) -> ServiceCategoryResponse | None:
        """Update permitted category metadata fields by ``canonical_key``."""
        cleaned_key = _normalize_canonical_key_lookup(canonical_key)
        updates = update.model_dump(exclude_unset=True)
        updates["updated_at"] = utc_now()
        doc = await self._find_one_and_update(
            {"canonical_key": cleaned_key},
            {"$set": updates},
            session=session,
        )
        return ServiceCategoryResponse.model_validate(doc) if doc is not None else None
