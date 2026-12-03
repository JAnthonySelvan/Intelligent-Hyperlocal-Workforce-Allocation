"""Pydantic v2 schemas for ``notifications``."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from .user import PyObjectIdStr
from .worker_common import normalize_required_text

NotificationType = Literal[
    "booking_created",
    "booking_accepted",
    "booking_rejected",
    "booking_completed",
    "booking_cancelled",
    "requirement_opportunity",
    "application_received",
    "invitation_received",
    "verification_updated",
    "message_received",
    "review_reminder",
]
NotificationReferenceType = Literal[
    "service_request",
    "booking",
    "helper_requirement",
    "helper_application",
    "conversation",
    "review",
]


class NotificationReadUpdateRequest(BaseModel):
    """Client payload to update notification read status."""

    model_config = ConfigDict(extra="forbid")

    is_read: bool


class NotificationResponse(BaseModel):
    """Full API/DB response schema for ``notifications``."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    recipient_id: PyObjectIdStr
    notification_type: NotificationType
    title: str
    body: str
    reference_type: NotificationReferenceType | None = None
    reference_id: PyObjectIdStr | None = None
    is_read: bool = False
    read_at: datetime | None = None
    expires_at: datetime | None = None
    created_at: datetime

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> str:
        return normalize_required_text(value, field_name="title", min_length=1, max_length=150)

    @field_validator("body", mode="before")
    @classmethod
    def validate_body(cls, value: object) -> str:
        return normalize_required_text(value, field_name="body", min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_notification_invariants(self) -> "NotificationResponse":
        if (self.reference_type is None) != (self.reference_id is None):
            raise ValueError("reference_type and reference_id must either both be set or both be null.")
        if self.is_read and self.read_at is None:
            raise ValueError("read_at is required when is_read is true.")
        if not self.is_read and self.read_at is not None:
            raise ValueError("read_at must be null when is_read is false.")
        if self.expires_at is not None and self.expires_at <= self.created_at:
            raise ValueError("expires_at must be later than created_at.")
        return self


Notification = NotificationResponse
