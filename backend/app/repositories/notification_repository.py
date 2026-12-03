"""Asynchronous repository for persisted ``notifications``."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from pymongo import DESCENDING

from ..schemas.notification import (
    NotificationReferenceType,
    NotificationResponse,
    NotificationType,
)
from .base import BaseRepository, to_object_id, utc_now


class NotificationRepository(BaseRepository):
    """Async data access repository for the ``notifications`` collection."""

    def __init__(self, database: Any) -> None:
        super().__init__(database, "notifications")

    async def create_notification(
        self,
        *,
        recipient_id: str | ObjectId,
        notification_type: NotificationType,
        title: str,
        body: str,
        reference_type: NotificationReferenceType | None = None,
        reference_id: str | ObjectId | None = None,
        session: Any | None = None,
    ) -> NotificationResponse:
        """Persist a notification document and validate its invariants."""
        recipient_oid = to_object_id(recipient_id, field_name="recipient_id")
        ref_oid = (
            to_object_id(reference_id, field_name="reference_id")
            if reference_id is not None
            else None
        )
        now = utc_now()
        doc: dict[str, Any] = {
            "recipient_id": recipient_oid,
            "notification_type": notification_type,
            "title": title,
            "body": body,
            "reference_type": reference_type,
            "reference_id": ref_oid,
            "is_read": False,
            "read_at": None,
            "expires_at": None,
            "created_at": now,
        }
        NotificationResponse.model_validate({**doc, "_id": ObjectId()})
        inserted_id = await self._insert_one(doc, session=session)
        doc["_id"] = inserted_id
        return NotificationResponse.model_validate(doc)

    async def list_by_recipient(
        self,
        recipient_id: str | ObjectId,
        *,
        limit: int = 30,
        session: Any | None = None,
    ) -> list[NotificationResponse]:
        """List notifications for an authenticated user ordered newest-first."""
        recipient_oid = to_object_id(recipient_id, field_name="recipient_id")
        docs = await self._find_many(
            {"recipient_id": recipient_oid},
            sort=[("created_at", DESCENDING)],
            limit=limit,
            session=session,
        )
        return [NotificationResponse.model_validate(doc) for doc in docs]

    async def mark_as_read(
        self,
        notification_id: str | ObjectId,
        *,
        recipient_id: str | ObjectId,
        session: Any | None = None,
    ) -> NotificationResponse | None:
        """Mark an owned notification as read safely."""
        notif_oid = to_object_id(notification_id, field_name="notification_id")
        recipient_oid = to_object_id(recipient_id, field_name="recipient_id")
        now = utc_now()
        doc = await self._find_one_and_update(
            {"_id": notif_oid, "recipient_id": recipient_oid},
            {"$set": {"is_read": True, "read_at": now}},
            session=session,
        )
        return NotificationResponse.model_validate(doc) if doc is not None else None
