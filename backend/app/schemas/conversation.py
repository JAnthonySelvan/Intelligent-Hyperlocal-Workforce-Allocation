"""Pydantic v2 request and response schemas for ``conversations``."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from .user import PyObjectIdStr
from .worker_common import normalize_required_text, reject_bool_numeric

ConversationContextType = Literal["booking", "helper_requirement"]
ConversationStatus = Literal["active", "archived", "closed"]


def _validate_sorted_distinct_participant_pair(participant_ids: list[str]) -> list[str]:
    """Ensure exactly 2 distinct participant ObjectIds normalized in ascending sorted order."""
    if len(participant_ids) != 2 or len(set(participant_ids)) != 2:
        raise ValueError("participant_ids must contain exactly 2 distinct user IDs.")
    return sorted(participant_ids)


def _validate_context_references(
    *,
    context_type: ConversationContextType,
    booking_id: str | None,
    helper_requirement_id: str | None,
) -> None:
    """Enforce mutually exclusive context references for conversations."""
    if context_type == "booking":
        if booking_id is None or helper_requirement_id is not None:
            raise ValueError(
                "booking context requires booking_id and must omit helper_requirement_id."
            )
    elif helper_requirement_id is None or booking_id is not None:
        raise ValueError(
            "helper_requirement context requires helper_requirement_id and must omit booking_id."
        )


class ConversationLastMessagePreview(BaseModel):
    """Bounded last-message summary embedded on ``conversations``."""

    model_config = ConfigDict(extra="forbid")

    message_id: PyObjectIdStr
    sender_id: PyObjectIdStr
    text_preview: str
    sent_at: datetime

    @field_validator("text_preview", mode="before")
    @classmethod
    def validate_preview(cls, value: object) -> str:
        return normalize_required_text(
            value, field_name="text_preview", min_length=1, max_length=120
        )


class ConversationCreateRequest(BaseModel):
    """Client payload to create or fetch a 1:1 context-scoped conversation."""

    model_config = ConfigDict(extra="forbid")

    participant_ids: list[PyObjectIdStr] = Field(..., min_length=2, max_length=2)
    context_type: ConversationContextType
    booking_id: PyObjectIdStr | None = None
    helper_requirement_id: PyObjectIdStr | None = None

    @field_validator("participant_ids")
    @classmethod
    def validate_participants(cls, participants: list[str]) -> list[str]:
        return _validate_sorted_distinct_participant_pair(participants)

    @model_validator(mode="after")
    def validate_context(self) -> "ConversationCreateRequest":
        _validate_context_references(
            context_type=self.context_type,
            booking_id=self.booking_id,
            helper_requirement_id=self.helper_requirement_id,
        )
        return self


class ConversationStatusUpdateRequest(BaseModel):
    """Client payload to change conversation thread status."""

    model_config = ConfigDict(extra="forbid")

    status: ConversationStatus


class ConversationResponse(BaseModel):
    """Full API/DB response schema for ``conversations``."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    participant_ids: list[PyObjectIdStr] = Field(..., min_length=2, max_length=2)
    context_type: ConversationContextType
    booking_id: PyObjectIdStr | None = None
    helper_requirement_id: PyObjectIdStr | None = None
    status: ConversationStatus = "active"
    last_message_preview: ConversationLastMessagePreview | None = None
    unread_counts: dict[str, int] = Field(default_factory=dict)
    last_message_at: datetime
    created_at: datetime
    updated_at: datetime

    @field_validator("participant_ids")
    @classmethod
    def validate_participants(cls, participants: list[str]) -> list[str]:
        return _validate_sorted_distinct_participant_pair(participants)

    @field_validator("unread_counts", mode="before")
    @classmethod
    def reject_bool_unread_counts(cls, counts: object) -> object:
        if isinstance(counts, dict):
            for count in counts.values():
                reject_bool_numeric(count)
        return counts

    @field_validator("unread_counts")
    @classmethod
    def validate_unread_counts(cls, counts: dict[str, int]) -> dict[str, int]:
        validated: dict[str, int] = {}
        for uid, count in counts.items():
            reject_bool_numeric(count)
            if not isinstance(count, int) or count < 0:
                raise ValueError(f"unread count for '{uid}' must be a non-negative integer.")
            validated[uid] = count
        return validated

    @model_validator(mode="after")
    def validate_conversation_document(self) -> "ConversationResponse":
        _validate_context_references(
            context_type=self.context_type,
            booking_id=self.booking_id,
            helper_requirement_id=self.helper_requirement_id,
        )
        participant_set = set(self.participant_ids)
        if not set(self.unread_counts.keys()).issubset(participant_set):
            raise ValueError("unread_counts keys must belong to conversation participant_ids.")
        if (
            self.last_message_preview is not None
            and self.last_message_preview.sender_id not in participant_set
        ):
            raise ValueError("last_message_preview.sender_id must be a conversation participant.")
        return self


Conversation = ConversationResponse
