"""Service layer for verified post-completion booking reviews and rating aggregates."""

from __future__ import annotations

import logging

from ..repositories.base import DuplicateKeyRepositoryError, InvalidIdentifierError, RepositoryError
from ..repositories.booking_repository import BookingRepository
from ..repositories.helper_profile_repository import HelperProfileRepository
from ..repositories.review_repository import ReviewRepository
from ..repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ..schemas.review import ReviewCreateRequest, ReviewResponse

logger = logging.getLogger(__name__)


class ReviewServiceError(RuntimeError):
    """Base error raised by ReviewService."""


class ReviewNotFoundError(ReviewServiceError):
    """Raised when target booking does not exist."""


class ReviewAuthorizationError(ReviewServiceError):
    """Raised when user is not the booking requester."""


class ReviewConflictError(ReviewServiceError):
    """Raised when booking is not completed or already reviewed."""


class ReviewValidationError(ReviewServiceError, ValueError):
    """Raised on malformed review identifiers."""


class ReviewDatabaseError(ReviewServiceError):
    """Raised when review persistence or rating aggregation fails."""


class ReviewService:
    """Enforces 1-review-per-completed-booking and safe provider aggregate updates."""

    def __init__(
        self,
        *,
        review_repository: ReviewRepository,
        booking_repository: BookingRepository,
        provider_profile_repository: ServiceProviderProfileRepository,
        helper_profile_repository: HelperProfileRepository | None = None,
    ) -> None:
        self._reviews = review_repository
        self._bookings = booking_repository
        self._provider_profiles = provider_profile_repository
        self._helper_profiles = helper_profile_repository

    async def submit_review(
        self,
        *,
        customer_id: str,
        payload: ReviewCreateRequest,
    ) -> ReviewResponse:
        """Create a genuine review for a completed customer booking and update aggregate rating."""
        try:
            booking = await self._bookings.find_by_id(payload.booking_id)
        except InvalidIdentifierError as exc:
            raise ReviewValidationError(str(exc)) from exc
        except RepositoryError as exc:
            logger.error("Failed loading booking for review (%s).", type(exc).__name__)
            raise ReviewDatabaseError("Failed to verify booking for review.") from exc

        if booking is None:
            raise ReviewNotFoundError("Booking was not found.")
        if booking.requester_id != customer_id:
            raise ReviewAuthorizationError(
                "Only the customer who placed the booking may submit this review."
            )
        if booking.status != "completed":
            raise ReviewConflictError(
                "Reviews can only be submitted after booking work is completed."
            )

        try:
            existing = await self._reviews.find_by_booking_and_reviewer(
                booking.id, customer_id
            )
            if existing is not None or booking.reviewed_by_requester:
                raise ReviewConflictError("This booking has already been reviewed.")

            review = await self._reviews.create_review(
                booking_id=booking.id,
                workflow_type=booking.workflow_type,
                canonical_category_key=booking.canonical_category_key,
                reviewer_id=customer_id,
                reviewee_id=booking.worker_id,
                worker_role=booking.worker_role,
                worker_profile_id=booking.worker_profile_id,
                rating=payload.rating,
                comment=payload.comment,
                tags=payload.tags,
            )

            all_reviews = await self._reviews.list_by_reviewee(booking.worker_id, limit=200)
            count = len(all_reviews)
            avg = sum(item.rating for item in all_reviews) / count if count > 0 else float(payload.rating)

            if booking.worker_role == "provider":
                await self._provider_profiles.update_rating_aggregate(
                    booking.worker_id,
                    rating_average=avg,
                    rating_count=count,
                )
            elif booking.worker_role == "helper" and self._helper_profiles is not None:
                await self._helper_profiles.update_rating_aggregate(
                    booking.worker_id,
                    rating_average=avg,
                    rating_count=count,
                )

            await self._bookings.update_status_conditionally(
                booking.id,
                expected_statuses=["completed"],
                new_status="completed",
                changed_by=customer_id,
                reason="Requester submitted post-completion review.",
                reviewed_by_requester=True,
            )
            return review
        except ReviewConflictError:
            raise
        except DuplicateKeyRepositoryError as exc:
            raise ReviewConflictError("This booking has already been reviewed.") from exc
        except RepositoryError as exc:
            logger.error("Review persistence failed (%s).", type(exc).__name__)
            raise ReviewDatabaseError("Failed to submit review.") from exc

    async def list_customer_reviews(self, customer_id: str) -> list[ReviewResponse]:
        """List reviews authored by authenticated customer."""
        try:
            return await self._reviews.list_by_reviewer(customer_id, limit=50)
        except RepositoryError as exc:
            logger.error("Failed listing reviews (%s).", type(exc).__name__)
            raise ReviewDatabaseError("Failed to load reviews.") from exc
