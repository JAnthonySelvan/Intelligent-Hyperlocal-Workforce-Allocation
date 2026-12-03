"""FastAPI HTTP endpoints for persisted user notifications (no fake real-time claims)."""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ...db.connection import get_database
from ...repositories.base import InvalidIdentifierError, RepositoryError
from ...repositories.notification_repository import NotificationRepository
from ...schemas.notification import NotificationResponse
from ...schemas.user import UserResponse
from ..dependencies.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def get_notification_repository(
    database: Annotated[Any, Depends(get_database)],
) -> NotificationRepository:
    return NotificationRepository(database)


@router.get(
    "",
    response_model=list[NotificationResponse],
    status_code=status.HTTP_200_OK,
    summary="List persisted database notifications for the authenticated user",
)
async def list_my_notifications(
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    repo: Annotated[NotificationRepository, Depends(get_notification_repository)],
    limit: Annotated[int, Query(ge=1, le=50)] = 25,
) -> list[NotificationResponse]:
    """Return persisted MongoDB notifications ordered newest-first."""
    try:
        return await repo.list_by_recipient(current_user.id, limit=limit)
    except RepositoryError as exc:
        logger.error("Failed loading notifications (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to load notifications.",
        ) from exc


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Mark a persisted notification as read",
)
async def mark_notification_read(
    notification_id: str,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    repo: Annotated[NotificationRepository, Depends(get_notification_repository)],
) -> NotificationResponse:
    """Update notification read flag strictly for its owner."""
    try:
        updated = await repo.mark_as_read(notification_id, recipient_id=current_user.id)
    except InvalidIdentifierError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except RepositoryError as exc:
        logger.error("Failed marking notification read (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update notification.",
        ) from exc

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Notification was not found."
        )
    return updated
