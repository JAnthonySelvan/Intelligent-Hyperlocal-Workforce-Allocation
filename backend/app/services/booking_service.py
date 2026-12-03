"""Service layer for Customer -> Service Provider booking creation and transitions."""

from __future__ import annotations

import logging
import math
import secrets
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from ..repositories.base import DuplicateKeyRepositoryError, InvalidIdentifierError, RepositoryError, utc_now
from ..repositories.booking_repository import BookingCreateRecord, BookingRepository
from ..repositories.helper_profile_repository import HelperProfileRepository
from ..repositories.helper_requirement_repository import HelperRequirementRepository
from ..repositories.notification_repository import NotificationRepository
from ..repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ..repositories.service_request_repository import ServiceRequestRepository
from ..repositories.user_repository import UserRepository
from ..schemas.booking import (
    BookingResponse,
    BookingServiceLocation,
    BookingStatus,
    _validate_optional_idempotency_key,
)
from ..schemas.helper_requirement import HelperRequirementResponse
from ..schemas.service_request import ServiceRequestResponse
from ..schemas.user import PyObjectIdStr, UserResponse
from ..schemas.worker_common import normalize_optional_text

logger = logging.getLogger(__name__)

BookingAction = Literal["accept", "reject", "start", "complete", "cancel"]


class BookingServiceError(RuntimeError):
    """Base error raised by BookingService."""


class BookingValidationError(BookingServiceError, ValueError):
    """Raised for invalid request payload or incompatible workflow inputs."""


class BookingNotFoundError(BookingServiceError):
    """Raised when the target booking, service request, or worker profile does not exist."""


class BookingAuthorizationError(BookingServiceError):
    """Raised when a user tries to view or mutate a booking they do not own."""


class BookingConflictError(BookingServiceError):
    """Raised for duplicates, capacity exhaustion, overlaps, or invalid transitions."""


class BookingDatabaseError(BookingServiceError):
    """Raised when a MongoDB operation fails unexpectedly."""


class CustomerSelectProviderRequest(BaseModel):
    """Minimal validated payload submitted by Customer when selecting a provider."""

    model_config = ConfigDict(extra="forbid")

    service_request_id: PyObjectIdStr
    worker_id: PyObjectIdStr
    worker_profile_id: PyObjectIdStr
    idempotency_key: str | None = None

    @field_validator("idempotency_key", mode="before")
    @classmethod
    def validate_idempotency_key(cls, value: object) -> str | None:
        return _validate_optional_idempotency_key(value)


class BookingActionRequest(BaseModel):
    """Optional reason payload for accept/reject/cancel booking transitions."""

    model_config = ConfigDict(extra="forbid")

    reason: str | None = None

    @field_validator("reason", mode="before")
    @classmethod
    def validate_reason(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="reason", max_length=500)


class BookingViewItem(BaseModel):
    """Privacy-preserving booking summary enriched with safe participant & request context."""

    model_config = ConfigDict(extra="forbid")

    booking: BookingResponse
    request_text: str | None = None
    selected_service_category: str | None = None
    requester_name: str | None = None
    worker_name: str | None = None
    street_line: str | None = None
    postal_code: str | None = None


def _haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    earth_radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * earth_radius_km * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


class BookingService:
    """Enforces ownership, eligibility re-validation, workload atomicity, and state rules."""

    def __init__(
        self,
        *,
        booking_repository: BookingRepository,
        service_request_repository: ServiceRequestRepository,
        user_repository: UserRepository,
        provider_profile_repository: ServiceProviderProfileRepository,
        notification_repository: NotificationRepository,
        helper_profile_repository: HelperProfileRepository | None = None,
        helper_requirement_repository: HelperRequirementRepository | None = None,
    ) -> None:
        self._bookings = booking_repository
        self._requests = service_request_repository
        self._users = user_repository
        self._provider_profiles = provider_profile_repository
        self._notifications = notification_repository
        self._helper_profiles = helper_profile_repository
        self._helper_reqs = helper_requirement_repository

    async def _persist_notification_safe(
        self,
        *,
        recipient_id: str,
        notification_type: Literal[
            "booking_created",
            "booking_accepted",
            "booking_rejected",
            "booking_completed",
            "booking_cancelled",
        ],
        title: str,
        body: str,
        booking_id: str,
    ) -> None:
        try:
            await self._notifications.create_notification(
                recipient_id=recipient_id,
                notification_type=notification_type,
                title=title,
                body=body,
                reference_type="booking",
                reference_id=booking_id,
            )
        except RepositoryError as exc:
            logger.warning(
                "Non-fatal error persisting notification (%s).", type(exc).__name__
            )

    async def create_c2p_booking(
        self,
        *,
        customer_id: str,
        payload: CustomerSelectProviderRequest,
    ) -> BookingResponse:
        """Create a pending_acceptance booking after full eligibility and duplicate checks."""
        try:
            if payload.idempotency_key is not None:
                existing = await self._bookings.find_by_idempotency_key(
                    customer_id, payload.idempotency_key
                )
                if existing is not None:
                    return existing

            service_req = await self._requests.find_by_id(
                payload.service_request_id, include_deleted=False
            )
            if service_req is None:
                raise BookingNotFoundError("Service request was not found.")
            if service_req.requester_id != customer_id:
                raise BookingAuthorizationError(
                    "You can only book providers for your own service request."
                )
            if service_req.workflow_type != "customer_to_provider":
                raise BookingValidationError(
                    "Provider selection applies only to customer_to_provider requests."
                )
            if service_req.status != "open" or service_req.canonical_category_key is None:
                raise BookingConflictError(
                    f"Service request cannot be booked from current status '{service_req.status}'."
                )

            existing_active = await self._bookings.find_active_for_service_request(
                service_req.id
            )
            if existing_active is not None:
                raise BookingConflictError(
                    "An active booking already exists for this service request."
                )

            worker_user = await self._users.find_by_id(payload.worker_id, include_deleted=False)
            if worker_user is None or worker_user.role != "provider":
                raise BookingNotFoundError("Selected service provider account was not found.")
            if worker_user.account_status != "active":
                raise BookingConflictError("Selected service provider account is not active.")

            profile = await self._provider_profiles.find_by_user_id(
                worker_user.id, include_deleted=False
            )
            if profile is None or profile.id != payload.worker_profile_id:
                raise BookingNotFoundError("Selected service provider profile was not found.")
            if profile.verification_status != "verified":
                raise BookingConflictError("Selected service provider is not verified.")
            if not profile.is_available:
                raise BookingConflictError("Selected service provider is currently unavailable.")
            if service_req.canonical_category_key not in profile.category_keys:
                raise BookingConflictError(
                    "Selected provider does not offer the requested service category."
                )
            if profile.current_workload >= profile.max_active_workload:
                raise BookingConflictError(
                    "Selected provider has reached maximum concurrent workload."
                )

            req_lon, req_lat = service_req.location.coordinates
            prov_lon, prov_lat = profile.location.coordinates
            distance_km = _haversine_km(req_lon, req_lat, prov_lon, prov_lat)
            if distance_km > min(100.0, profile.service_radius_km):
                raise BookingConflictError(
                    "Service request falls outside the provider's stated service radius."
                )

            overlap = await self._bookings.has_overlapping_active_booking(
                worker_user.id,
                scheduled_start=service_req.scheduled_start,
                scheduled_end=service_req.scheduled_end,
            )
            if overlap:
                raise BookingConflictError(
                    "Selected provider already has an overlapping scheduled booking."
                )

            locked_request = await self._requests.update_status(
                service_req.id,
                expected_statuses=["open"],
                new_status="provider_selected",
            )
            if locked_request is None:
                raise BookingConflictError(
                    "Service request was modified concurrently and is no longer open."
                )

            booking_code = f"BK-{utc_now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
            record = BookingCreateRecord(
                booking_code=booking_code,
                workflow_type="customer_to_provider",
                service_request_id=service_req.id,
                requester_id=customer_id,
                requester_role="customer",
                worker_id=worker_user.id,
                worker_role="provider",
                worker_profile_id=profile.id,
                canonical_category_key=service_req.canonical_category_key,
                scheduled_start=service_req.scheduled_start,
                scheduled_end=service_req.scheduled_end,
                expected_duration_hours=service_req.expected_duration_hours,
                service_location=BookingServiceLocation(
                    location=service_req.location,
                    city=service_req.address.city,
                    locality=service_req.address.locality,
                    location_zone=service_req.address.location_zone,
                    address_unlocked=False,
                ),
                status="pending_acceptance",
                changed_by=customer_id,
                initial_reason="Customer selected provider for service request.",
                idempotency_key=payload.idempotency_key,
            )

            try:
                created = await self._bookings.create_booking(record)
            except Exception:
                # Compensating unlock if booking creation failed (e.g., duplicate key race)
                await self._requests.update_status(
                    service_req.id,
                    expected_statuses=["provider_selected"],
                    new_status="open",
                    clear_selected_booking=True,
                )
                raise

        except (
            BookingValidationError,
            BookingNotFoundError,
            BookingAuthorizationError,
            BookingConflictError,
        ):
            raise
        except DuplicateKeyRepositoryError as exc:
            raise BookingConflictError(
                "Duplicate booking request or conflicting idempotency key."
            ) from exc
        except InvalidIdentifierError as exc:
            raise BookingValidationError(str(exc)) from exc
        except RepositoryError as exc:
            logger.error("Booking creation failed in repository (%s).", type(exc).__name__)
            raise BookingDatabaseError("Failed to create booking due to a database error.") from exc

        await self._persist_notification_safe(
            recipient_id=worker_user.id,
            notification_type="booking_created",
            title="New Booking Request",
            body=(
                f"You received booking {created.booking_code} for "
                f"{service_req.selected_service_category} in {service_req.address.city}."
            ),
            booking_id=created.id,
        )
        return created

    async def list_bookings_for_user(
        self,
        *,
        user: UserResponse,
        status_filter: BookingStatus | None = None,
        limit: int = 50,
    ) -> list[BookingViewItem]:
        """List authorized bookings for Customer or Worker without leaking private fields."""
        try:
            if user.role == "customer":
                bookings = await self._bookings.list_by_requester(
                    user.id, status=status_filter, limit=limit
                )
            elif user.role == "provider":
                worker_bookings = await self._bookings.list_by_worker(
                    user.id, status=status_filter, limit=limit
                )
                requester_bookings = await self._bookings.list_by_requester(
                    user.id, status=status_filter, limit=limit
                )
                seen_ids: set[str] = set()
                bookings = []
                for bk in [*worker_bookings, *requester_bookings]:
                    if bk.id not in seen_ids:
                        seen_ids.add(bk.id)
                        bookings.append(bk)
            elif user.role == "helper":
                bookings = await self._bookings.list_by_worker(
                    user.id, status=status_filter, limit=limit
                )
            else:
                raise BookingAuthorizationError("Role is not permitted to list personal bookings.")

            items: list[BookingViewItem] = []
            for booking in bookings:
                req_doc: ServiceRequestResponse | None = None
                helper_req_doc: HelperRequirementResponse | None = None
                if booking.service_request_id is not None:
                    req_doc = await self._requests.find_by_id(booking.service_request_id)
                if booking.helper_requirement_id is not None and self._helper_reqs is not None:
                    helper_req_doc = await self._helper_reqs.find_by_id(
                        booking.helper_requirement_id
                    )
                requester = await self._users.find_by_id(booking.requester_id)
                worker = await self._users.find_by_id(booking.worker_id)

                can_view_address = (
                    user.id == booking.requester_id or booking.service_location.address_unlocked
                )
                request_summary = (
                    req_doc.request_text
                    if req_doc is not None
                    else (helper_req_doc.title if helper_req_doc is not None else None)
                )
                category_label = (
                    req_doc.selected_service_category
                    if req_doc is not None
                    else (
                        helper_req_doc.required_skill_label
                        if helper_req_doc is not None
                        else booking.canonical_category_key
                    )
                )
                address_obj = (
                    req_doc.address
                    if req_doc is not None
                    else (helper_req_doc.address if helper_req_doc is not None else None)
                )
                items.append(
                    BookingViewItem(
                        booking=booking,
                        request_text=request_summary,
                        selected_service_category=category_label,
                        requester_name=requester.full_name if requester is not None else None,
                        worker_name=worker.full_name if worker is not None else None,
                        street_line=(
                            address_obj.street_line
                            if address_obj is not None and can_view_address
                            else None
                        ),
                        postal_code=(
                            address_obj.postal_code
                            if address_obj is not None and can_view_address
                            else None
                        ),
                    )
                )
            return items
        except BookingAuthorizationError:
            raise
        except RepositoryError as exc:
            logger.error("Failed listing bookings (%s).", type(exc).__name__)
            raise BookingDatabaseError("Failed to retrieve bookings.") from exc

    async def transition_booking(
        self,
        *,
        booking_id: str,
        actor: UserResponse,
        action: BookingAction,
        reason: str | None = None,
    ) -> BookingResponse:
        """Execute an authorized forward-only booking status transition."""
        try:
            booking = await self._bookings.find_by_id(booking_id)
        except InvalidIdentifierError as exc:
            raise BookingValidationError(str(exc)) from exc
        except RepositoryError as exc:
            logger.error("Failed fetching booking (%s).", type(exc).__name__)
            raise BookingDatabaseError("Failed to load booking.") from exc

        if booking is None:
            raise BookingNotFoundError("Booking was not found.")

        if action in {"accept", "reject", "start", "complete"}:
            if actor.role != booking.worker_role or booking.worker_id != actor.id:
                raise BookingAuthorizationError(
                    "Only the assigned worker may perform this booking action."
                )
        elif action == "cancel":
            if actor.role != booking.requester_role or booking.requester_id != actor.id:
                raise BookingAuthorizationError(
                    "Only the booking requester may cancel this booking."
                )

        now = utc_now()
        try:
            if action == "accept":
                return await self._accept_booking(booking, actor_id=actor.id, reason=reason, now=now)
            if action == "reject":
                return await self._reject_booking(booking, actor_id=actor.id, reason=reason, now=now)
            if action == "start":
                return await self._start_booking(booking, actor_id=actor.id, reason=reason, now=now)
            if action == "complete":
                return await self._complete_booking(booking, actor_id=actor.id, reason=reason, now=now)
            return await self._cancel_booking(booking, actor_id=actor.id, reason=reason, now=now)
        except (BookingConflictError, BookingAuthorizationError, BookingNotFoundError):
            raise
        except RepositoryError as exc:
            logger.error("Booking transition '%s' failed (%s).", action, type(exc).__name__)
            raise BookingDatabaseError("Failed to update booking status.") from exc

    async def _accept_booking(
        self, booking: BookingResponse, *, actor_id: str, reason: str | None, now: Any
    ) -> BookingResponse:
        if booking.status != "pending_acceptance":
            raise BookingConflictError(
                f"Cannot accept booking from status '{booking.status}'."
            )

        overlap = await self._bookings.has_overlapping_active_booking(
            actor_id,
            scheduled_start=booking.scheduled_start,
            scheduled_end=booking.scheduled_end,
            exclude_booking_id=booking.id,
        )
        if overlap:
            raise BookingConflictError(
                "You already have an overlapping accepted or in-progress booking."
            )

        if booking.worker_role == "provider":
            reserved_profile = await self._provider_profiles.increment_workload_conditionally(
                actor_id
            )
        elif self._helper_profiles is not None:
            reserved_profile = await self._helper_profiles.increment_workload_conditionally(
                actor_id
            )
        else:
            reserved_profile = None
        if reserved_profile is None:
            raise BookingConflictError(
                "Cannot accept booking: profile unavailable, unverified, or workload limit reached."
            )

        updated = await self._bookings.update_status_conditionally(
            booking.id,
            expected_statuses=["pending_acceptance"],
            new_status="accepted",
            changed_by=actor_id,
            reason=reason or "Worker accepted the booking.",
            worker_id=actor_id,
            responded_at=now,
            address_unlocked=True,
        )
        if updated is None:
            if booking.worker_role == "provider":
                await self._provider_profiles.decrement_workload_safely(actor_id)
            elif self._helper_profiles is not None:
                await self._helper_profiles.decrement_workload_safely(actor_id)
            raise BookingConflictError("Booking status changed concurrently before acceptance.")

        if booking.service_request_id is not None:
            await self._requests.update_status(
                booking.service_request_id,
                expected_statuses=["provider_selected", "open"],
                new_status="booked",
                selected_booking_id=updated.id,
            )

        await self._persist_notification_safe(
            recipient_id=booking.requester_id,
            notification_type="booking_accepted",
            title="Booking Accepted",
            body=f"Your booking {updated.booking_code} has been accepted by the provider.",
            booking_id=updated.id,
        )
        return updated

    async def _reject_booking(
        self, booking: BookingResponse, *, actor_id: str, reason: str | None, now: Any
    ) -> BookingResponse:
        if booking.status != "pending_acceptance":
            raise BookingConflictError(
                f"Cannot reject booking from status '{booking.status}'."
            )

        updated = await self._bookings.update_status_conditionally(
            booking.id,
            expected_statuses=["pending_acceptance"],
            new_status="rejected",
            changed_by=actor_id,
            reason=reason or "Provider declined the booking request.",
            worker_id=actor_id,
            responded_at=now,
        )
        if updated is None:
            raise BookingConflictError("Booking status changed concurrently.")

        if booking.service_request_id is not None:
            await self._requests.update_status(
                booking.service_request_id,
                expected_statuses=["provider_selected"],
                new_status="open",
                clear_selected_booking=True,
            )

        await self._persist_notification_safe(
            recipient_id=booking.requester_id,
            notification_type="booking_rejected",
            title="Booking Declined",
            body=(
                f"Booking {updated.booking_code} was declined. "
                "Your service request is open to select another provider."
            ),
            booking_id=updated.id,
        )
        return updated

    async def _start_booking(
        self, booking: BookingResponse, *, actor_id: str, reason: str | None, now: Any
    ) -> BookingResponse:
        if booking.status != "accepted":
            raise BookingConflictError(
                f"Cannot start booking from status '{booking.status}'."
            )

        updated = await self._bookings.update_status_conditionally(
            booking.id,
            expected_statuses=["accepted"],
            new_status="in_progress",
            changed_by=actor_id,
            reason=reason or "Service work started.",
            worker_id=actor_id,
            started_at=now,
        )
        if updated is None:
            raise BookingConflictError("Booking status changed concurrently.")
        return updated

    async def _complete_booking(
        self, booking: BookingResponse, *, actor_id: str, reason: str | None, now: Any
    ) -> BookingResponse:
        if booking.status != "in_progress":
            raise BookingConflictError(
                f"Cannot complete booking from status '{booking.status}'."
            )

        updated = await self._bookings.update_status_conditionally(
            booking.id,
            expected_statuses=["in_progress"],
            new_status="completed",
            changed_by=actor_id,
            reason=reason or "Service work completed.",
            worker_id=actor_id,
            completed_at=now,
        )
        if updated is None:
            raise BookingConflictError("Booking status changed concurrently.")

        if booking.worker_role == "provider":
            await self._provider_profiles.decrement_workload_safely(
                actor_id, increment_completed=True
            )
        elif self._helper_profiles is not None:
            await self._helper_profiles.decrement_workload_safely(
                actor_id, increment_completed=True
            )
        await self._persist_notification_safe(
            recipient_id=booking.requester_id,
            notification_type="booking_completed",
            title="Service Completed",
            body=f"Booking {updated.booking_code} was marked completed. You can now submit a review.",
            booking_id=updated.id,
        )
        return updated

    async def _cancel_booking(
        self, booking: BookingResponse, *, actor_id: str, reason: str | None, now: Any
    ) -> BookingResponse:
        if booking.status not in {"pending_acceptance", "accepted"}:
            raise BookingConflictError(
                f"Cannot cancel booking from status '{booking.status}'."
            )

        was_accepted = booking.status == "accepted"
        updated = await self._bookings.update_status_conditionally(
            booking.id,
            expected_statuses=["pending_acceptance", "accepted"],
            new_status="cancelled_by_requester",
            changed_by=actor_id,
            reason=reason or "Cancelled by customer.",
            requester_id=actor_id,
            cancelled_at=now,
            cancellation_reason=reason or "Cancelled by customer.",
        )
        if updated is None:
            raise BookingConflictError("Booking status changed concurrently.")

        if was_accepted:
            if booking.worker_role == "provider":
                await self._provider_profiles.decrement_workload_safely(booking.worker_id)
            elif self._helper_profiles is not None:
                await self._helper_profiles.decrement_workload_safely(booking.worker_id)

        if booking.service_request_id is not None and not was_accepted:
            await self._requests.update_status(
                booking.service_request_id,
                expected_statuses=["provider_selected"],
                new_status="open",
                clear_selected_booking=True,
            )

        await self._persist_notification_safe(
            recipient_id=booking.worker_id,
            notification_type="booking_cancelled",
            title="Booking Cancelled",
            body=f"Customer cancelled booking {updated.booking_code}.",
            booking_id=updated.id,
        )
        return updated
