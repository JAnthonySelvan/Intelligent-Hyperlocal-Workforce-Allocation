"""Service layer for public service category catalog retrieval."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field

from ..repositories.base import RepositoryError
from ..repositories.service_category_repository import ServiceCategoryRepository
from ..schemas.service_category import ServiceCategoryResponse, ServiceCategoryWorkerType
from ..schemas.service_request import WorkflowType
from ..schemas.user import PyObjectIdStr

logger = logging.getLogger(__name__)


class ServiceCategoryServiceError(RuntimeError):
    """Base error raised during service category retrieval."""


class ServiceCategoryDatabaseError(ServiceCategoryServiceError):
    """Raised when loading service categories from MongoDB fails unexpectedly."""


class PublicServiceCategoryItem(BaseModel):
    """Public read-only service category summary derived from ``service_categories``."""

    model_config = ConfigDict(extra="forbid")

    id: PyObjectIdStr
    canonical_key: str
    display_name: str
    worker_type: ServiceCategoryWorkerType
    description: str
    supported_workflows: list[WorkflowType]
    is_active: bool


class ServiceCategoryListResult(BaseModel):
    """Typed public listing response for active marketplace service categories."""

    model_config = ConfigDict(extra="forbid")

    total_count: int = Field(..., ge=0)
    categories: list[PublicServiceCategoryItem]


class ServiceCategoryService:
    """Provides active catalog categories without exposing database internals to routes."""

    def __init__(self, *, service_category_repository: ServiceCategoryRepository) -> None:
        self._categories = service_category_repository

    async def list_public_categories(
        self,
        *,
        worker_type: ServiceCategoryWorkerType | None = None,
        workflow_type: WorkflowType | None = None,
        limit: int = 50,
    ) -> ServiceCategoryListResult:
        """Fetch active service categories optionally scoped by worker type or workflow."""
        try:
            records: list[ServiceCategoryResponse] = await self._categories.list_categories(
                worker_type=worker_type,
                is_active=True,
                workflow_type=workflow_type,
                limit=limit,
            )
        except RepositoryError as exc:
            logger.error("Failed to retrieve active service categories (%s).", type(exc).__name__)
            raise ServiceCategoryDatabaseError(
                "Failed to load service categories due to a database error."
            ) from exc

        items = [
            PublicServiceCategoryItem(
                id=record.id,
                canonical_key=record.canonical_key,
                display_name=record.display_name,
                worker_type=record.worker_type,
                description=record.description,
                supported_workflows=list(record.supported_workflows),
                is_active=record.is_active,
            )
            for record in records
        ]
        return ServiceCategoryListResult(total_count=len(items), categories=items)
