"""Pydantic v2 request and response schemas for ``reviews``."""

from __future__ import annotations

from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from .booking import BookingWorkflowType, WorkerRole
from .service_request import resolve_and_validate_workflow_category
from .user import PyObjectIdStr
from .worker_common import (
    deduplicate_preserving_order,
    normalize_optional_text,
    normalize_required_text,
    reject_bool_numeric,
)


def _normalize_review_tags(tags: list[str] | None) -> list[str] | None:
    if tags is None:
        return None
    cleaned = [
        normalize_required_text(tag, field_name="tag", min_length=1, max_length=50).lower()
        for tag in tags
    ]
    return deduplicate_preserving_order(cleaned)


class ReviewCreateRequest(BaseModel):
    """Client payload for submitting a post-completion booking review."""

    model_config = ConfigDict(extra="forbid")

    booking_id: PyObjectIdStr
    rating: int = Field(..., ge=1, le=5)
    comment: str | None = None
    tags: list[str] = Field(default_factory=list)

    @field_validator("rating", mode="before")
    @classmethod
    def reject_bool_rating(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("comment", mode="before")
    @classmethod
    def validate_comment(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="comment", max_length=1500)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, tags: list[str]) -> list[str]:
        normalized = _normalize_review_tags(tags)
        assert normalized is not None
        return normalized


class ReviewUpdateRequest(BaseModel):
    """Client-mutable review fields (system/reference/moderation fields excluded)."""

    model_config = ConfigDict(extra="forbid")

    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = None
    tags: list[str] | None = None

    @field_validator("rating", mode="before")
    @classmethod
    def reject_bool_rating(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("comment", mode="before")
    @classmethod
    def validate_comment(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="comment", max_length=1500)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, tags: list[str] | None) -> list[str] | None:
        return _normalize_review_tags(tags)

    @model_validator(mode="after")
    def validate_non_empty_update(self) -> "ReviewUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one updatable field must be provided.")
        if "rating" in self.model_fields_set and self.rating is None:
            raise ValueError("rating cannot be set to null.")
        if "tags" in self.model_fields_set and self.tags is None:
            raise ValueError("tags cannot be set to null.")
        return self


class ReviewResponse(BaseModel):
    """Full API/DB response schema for ``reviews``."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    booking_id: PyObjectIdStr
    workflow_type: BookingWorkflowType
    canonical_category_key: str
    reviewer_id: PyObjectIdStr
    reviewee_id: PyObjectIdStr
    worker_role: WorkerRole
    worker_profile_id: PyObjectIdStr
    rating: int = Field(..., ge=1, le=5)
    comment: str | None = None
    tags: list[str] = Field(default_factory=list)
    is_visible: bool = True
    created_at: datetime
    updated_at: datetime

    @field_validator("rating", mode="before")
    @classmethod
    def reject_bool_rating(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("canonical_category_key", mode="before")
    @classmethod
    def validate_category_key(cls, value: object) -> str:
        return normalize_required_text(
            value, field_name="canonical_category_key", min_length=2, max_length=100
        )

    @field_validator("comment", mode="before")
    @classmethod
    def validate_comment(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="comment", max_length=1500)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, tags: list[str]) -> list[str]:
        normalized = _normalize_review_tags(tags)
        assert normalized is not None
        return normalized

    @model_validator(mode="after")
    def validate_review_document(self) -> "ReviewResponse":
        if self.reviewer_id == self.reviewee_id:
            raise ValueError("reviewer_id and reviewee_id must belong to different users.")
        resolve_and_validate_workflow_category(
            self.workflow_type, self.canonical_category_key, None
        )
        return self


Review = ReviewResponse
