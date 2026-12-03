"""Asynchronous repository for completed booking ``reviews``."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from pymongo import DESCENDING

from ..schemas.booking import BookingWorkflowType, WorkerRole
from ..schemas.review import ReviewResponse
from .base import BaseRepository, to_object_id, utc_now


class ReviewRepository(BaseRepository):
    """Async data access repository for the ``reviews`` collection."""

    def __init__(self, database: Any) -> None:
        super().__init__(database, "reviews")

    async def create_review(
        self,
        *,
        booking_id: str | ObjectId,
        workflow_type: BookingWorkflowType,
        canonical_category_key: str,
        reviewer_id: str | ObjectId,
        reviewee_id: str | ObjectId,
        worker_role: WorkerRole,
        worker_profile_id: str | ObjectId,
        rating: int,
        comment: str | None = None,
        tags: list[str] | None = None,
        session: Any | None = None,
    ) -> ReviewResponse:
        """Insert a review record after validating domain invariants."""
        now = utc_now()
        doc: dict[str, Any] = {
            "booking_id": to_object_id(booking_id, field_name="booking_id"),
            "workflow_type": workflow_type,
            "canonical_category_key": canonical_category_key,
            "reviewer_id": to_object_id(reviewer_id, field_name="reviewer_id"),
            "reviewee_id": to_object_id(reviewee_id, field_name="reviewee_id"),
            "worker_role": worker_role,
            "worker_profile_id": to_object_id(
                worker_profile_id, field_name="worker_profile_id"
            ),
            "rating": int(rating),
            "comment": comment,
            "tags": list(tags or []),
            "is_visible": True,
            "created_at": now,
            "updated_at": now,
        }
        ReviewResponse.model_validate({**doc, "_id": ObjectId()})
        inserted_id = await self._insert_one(doc, session=session)
        doc["_id"] = inserted_id
        return ReviewResponse.model_validate(doc)

    async def find_by_booking_and_reviewer(
        self,
        booking_id: str | ObjectId,
        reviewer_id: str | ObjectId,
        *,
        session: Any | None = None,
    ) -> ReviewResponse | None:
        """Check whether ``reviewer_id`` has already reviewed ``booking_id``."""
        doc = await self._find_one(
            {
                "booking_id": to_object_id(booking_id, field_name="booking_id"),
                "reviewer_id": to_object_id(reviewer_id, field_name="reviewer_id"),
            },
            session=session,
        )
        return ReviewResponse.model_validate(doc) if doc is not None else None

    async def list_by_reviewer(
        self,
        reviewer_id: str | ObjectId,
        *,
        limit: int = 50,
        session: Any | None = None,
    ) -> list[ReviewResponse]:
        """List reviews authored by a customer or requester."""
        docs = await self._find_many(
            {"reviewer_id": to_object_id(reviewer_id, field_name="reviewer_id")},
            sort=[("created_at", DESCENDING)],
            limit=limit,
            session=session,
        )
        return [ReviewResponse.model_validate(doc) for doc in docs]

    async def list_by_reviewee(
        self,
        reviewee_id: str | ObjectId,
        *,
        limit: int = 100,
        session: Any | None = None,
    ) -> list[ReviewResponse]:
        """List visible reviews received by a worker."""
        docs = await self._find_many(
            {
                "reviewee_id": to_object_id(reviewee_id, field_name="reviewee_id"),
                "is_visible": True,
            },
            sort=[("created_at", DESCENDING)],
            limit=limit,
            session=session,
        )
        return [ReviewResponse.model_validate(doc) for doc in docs]

    async def count_visible(self, *, session: Any | None = None) -> int:
        """Count visible persisted booking reviews."""
        return await self._count_documents({"is_visible": True}, session=session)
