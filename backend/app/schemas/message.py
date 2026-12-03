"""Pydantic v2 request and response schemas for ``messages``."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

from .user import PyObjectIdStr
from .worker_common import deduplicate_preserving_order, normalize_required_text

MessageType = Literal["text", "system"]


class MessageCreateRequest(BaseModel):
    """Client payload for sending a user message in a conversation."""

    model_config = ConfigDict(extra="forbid")

    conversation_id: PyObjectIdStr
    message_type: Literal["text"] = "text"
    body: str

    @field_validator("body", mode="before")
    @classmethod
    def validate_body(cls, value: object) -> str:
        return normalize_required_text(value, field_name="body", min_length=1, max_length=2000)


class MessageResponse(BaseModel):
    """Full API/DB response schema for ``messages``."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    conversation_id: PyObjectIdStr
    sender_id: PyObjectIdStr
    message_type: MessageType = "text"
    body: str
    read_by_user_ids: list[PyObjectIdStr] = Field(default_factory=list)
    is_deleted: bool = False
    created_at: datetime

    @field_validator("body", mode="before")
    @classmethod
    def validate_body(cls, value: object) -> str:
        return normalize_required_text(value, field_name="body", min_length=1, max_length=2000)

    @field_validator("read_by_user_ids")
    @classmethod
    def dedupe_read_users(cls, users: list[str]) -> list[str]:
        return deduplicate_preserving_order(users)


Message = MessageResponse
