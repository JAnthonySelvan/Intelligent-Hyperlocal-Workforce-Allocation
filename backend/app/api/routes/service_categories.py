"""Public HTTP routes for active marketplace service categories."""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ...db.connection import get_database
from ...repositories.service_category_repository import ServiceCategoryRepository
from ...schemas.service_category import ServiceCategoryWorkerType
from ...schemas.service_request import WorkflowType
from ...services.service_category_service import (
    ServiceCategoryDatabaseError,
    ServiceCategoryListResult,
    ServiceCategoryService,
    ServiceCategoryServiceError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/service-categories", tags=["Service Categories"])


def get_service_category_service(
    database: Annotated[Any, Depends(get_database)],
) -> ServiceCategoryService:
    """Construct ``ServiceCategoryService`` with request-scoped repository."""
    return ServiceCategoryService(
        service_category_repository=ServiceCategoryRepository(database),
    )


@router.get(
    "",
    response_model=ServiceCategoryListResult,
    status_code=status.HTTP_200_OK,
    summary="List active canonical service categories",
)
async def list_service_categories(
    service: Annotated[ServiceCategoryService, Depends(get_service_category_service)],
    worker_type: ServiceCategoryWorkerType | None = None,
    workflow_type: WorkflowType | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> ServiceCategoryListResult:
    """Return active service categories from the ``service_categories`` collection."""
    try:
        return await service.list_public_categories(
            worker_type=worker_type,
            workflow_type=workflow_type,
            limit=limit,
        )
    except (ServiceCategoryDatabaseError, ServiceCategoryServiceError) as exc:
        logger.error("Service category endpoint failure (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve service categories due to an internal error.",
        ) from exc
