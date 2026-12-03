"""Admin platform analytics, worker verification, and account moderation service."""

from __future__ import annotations

import logging
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..repositories.base import InvalidIdentifierError, RepositoryError
from ..repositories.booking_repository import BookingRepository
from ..repositories.helper_application_repository import HelperApplicationRepository
from ..repositories.helper_profile_repository import HelperProfileRepository
from ..repositories.helper_requirement_repository import HelperRequirementRepository
from ..repositories.notification_repository import NotificationRepository
from ..repositories.review_repository import ReviewRepository
from ..repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ..repositories.service_request_repository import ServiceRequestRepository
from ..repositories.user_repository import UserRepository
from ..schemas.user import AccountStatus, UserResponse, UserRole
from ..schemas.worker_common import VerificationStatus, normalize_optional_text

logger = logging.getLogger(__name__)


class AdminServiceError(Exception):
    """Base error raised by ``AdminService``."""


class AdminNotFoundError(AdminServiceError):
    """Raised when the target profile or user does not exist."""


class AdminValidationError(AdminServiceError):
    """Raised on invalid identifiers or forbidden status transitions."""


class AdminConflictError(AdminServiceError):
    """Raised on prohibited moderation actions such as suspending admin accounts."""


class AdminDatabaseError(AdminServiceError):
    """Raised on unexpected MongoDB failures."""


class AdminOverviewResponse(BaseModel):
    """Real MongoDB counts powering the Platform Admin Console."""

    model_config = ConfigDict(extra="forbid")

    total_users: int
    total_customers: int
    total_providers: int
    total_helpers: int
    pending_provider_verifications: int
    verified_providers: int
    pending_helper_verifications: int
    verified_helpers: int
    open_service_requests: int
    total_bookings: int
    active_bookings: int
    completed_bookings: int
    open_helper_requirements: int
    total_helper_applications: int
    visible_reviews_count: int


class AdminWorkerRecord(BaseModel):
    """Safe moderation projection combining worker profile and safe user identity."""

    model_config = ConfigDict(extra="forbid")

    profile_id: str
    user_id: str
    worker_role: Literal["provider", "helper"]
    full_name: str
    email: str
    account_status: AccountStatus
    verification_status: VerificationStatus
    is_available: bool
    city: str
    locality: str | None = None
    primary_category_or_skills: list[str] = Field(default_factory=list)
    experience_years: float
    current_workload: int
    max_active_workload: int
    completed_jobs_count: int


class AdminVerificationUpdateRequest(BaseModel):
    """Admin moderation update for provider/helper verification status."""

    model_config = ConfigDict(extra="forbid")

    verification_status: VerificationStatus
    reason: str | None = None

    @field_validator("reason", mode="before")
    @classmethod
    def clean_reason(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="reason", max_length=300)


class AdminUserStatusUpdateRequest(BaseModel):
    """Admin moderation update for activating or suspending a non-admin account."""

    model_config = ConfigDict(extra="forbid")

    account_status: Literal["active", "suspended"]


class AdminService:
    """Platform moderation and real database overview aggregations."""

    def __init__(
        self,
        *,
        user_repository: UserRepository,
        provider_profile_repository: ServiceProviderProfileRepository,
        helper_profile_repository: HelperProfileRepository,
        service_request_repository: ServiceRequestRepository,
        booking_repository: BookingRepository,
        review_repository: ReviewRepository,
        helper_requirement_repository: HelperRequirementRepository | None = None,
        helper_application_repository: HelperApplicationRepository | None = None,
        notification_repository: NotificationRepository | None = None,
    ) -> None:
        self._users = user_repository
        self._providers = provider_profile_repository
        self._helpers = helper_profile_repository
        self._requests = service_request_repository
        self._bookings = booking_repository
        self._reviews = review_repository
        self._helper_reqs = helper_requirement_repository
        self._helper_apps = helper_application_repository
        self._notifications = notification_repository

    async def get_overview(self) -> AdminOverviewResponse:
        """Compute live platform counts from MongoDB repositories."""
        try:
            total_users = await self._users.count_matching()
            total_customers = await self._users.count_matching(role="customer")
            total_providers = await self._users.count_matching(role="provider")
            total_helpers = await self._users.count_matching(role="helper")
            pending_prov = await self._providers.count_matching(verification_status="pending")
            verified_prov = await self._providers.count_matching(verification_status="verified")
            pending_help = await self._helpers.count_matching(verification_status="pending")
            verified_help = await self._helpers.count_matching(verification_status="verified")
            open_reqs = await self._requests.count_matching(status="open")
            total_bookings = await self._bookings.count_matching()
            pending_bookings = await self._bookings.count_matching(status="pending_acceptance")
            accepted_bookings = await self._bookings.count_matching(status="accepted")
            in_progress_bookings = await self._bookings.count_matching(status="in_progress")
            completed_bookings = await self._bookings.count_matching(status="completed")
            open_helper_reqs = (
                await self._helper_reqs.count_matching(status="open")
                if self._helper_reqs is not None
                else 0
            )
            total_helper_apps = (
                await self._helper_apps.count_matching() if self._helper_apps is not None else 0
            )
            visible_reviews = await self._reviews.count_visible()
        except RepositoryError as exc:
            logger.error("Failed building admin overview (%s).", type(exc).__name__)
            raise AdminDatabaseError("Failed loading platform analytics from database.") from exc

        return AdminOverviewResponse(
            total_users=total_users,
            total_customers=total_customers,
            total_providers=total_providers,
            total_helpers=total_helpers,
            pending_provider_verifications=pending_prov,
            verified_providers=verified_prov,
            pending_helper_verifications=pending_help,
            verified_helpers=verified_help,
            open_service_requests=open_reqs,
            total_bookings=total_bookings,
            active_bookings=pending_bookings + accepted_bookings + in_progress_bookings,
            completed_bookings=completed_bookings,
            open_helper_requirements=open_helper_reqs,
            total_helper_applications=total_helper_apps,
            visible_reviews_count=visible_reviews,
        )

    async def list_workers(
        self,
        *,
        worker_role: Literal["provider", "helper"] | None = None,
        verification_status: VerificationStatus | None = None,
        limit: int = 100,
    ) -> list[AdminWorkerRecord]:
        """List service provider and/or helper profiles enriched with safe user info."""
        records: list[AdminWorkerRecord] = []
        try:
            if worker_role in {None, "provider"}:
                providers = await self._providers.list_for_admin(
                    verification_status=verification_status, limit=limit
                )
                for prof in providers:
                    user = await self._users.find_by_id(prof.user_id)
                    if user is None:
                        continue
                    records.append(
                        AdminWorkerRecord(
                            profile_id=prof.id,
                            user_id=user.id,
                            worker_role="provider",
                            full_name=user.full_name,
                            email=user.email,
                            account_status=user.account_status,
                            verification_status=prof.verification_status,
                            is_available=prof.is_available,
                            city=prof.city,
                            locality=prof.locality,
                            primary_category_or_skills=[prof.primary_category_key, *prof.skills],
                            experience_years=prof.experience_years,
                            current_workload=prof.current_workload,
                            max_active_workload=prof.max_active_workload,
                            completed_jobs_count=prof.completed_jobs_count,
                        )
                    )

            if worker_role in {None, "helper"}:
                helpers = await self._helpers.list_for_admin(
                    verification_status=verification_status, limit=limit
                )
                for prof in helpers:
                    user = await self._users.find_by_id(prof.user_id)
                    if user is None:
                        continue
                    records.append(
                        AdminWorkerRecord(
                            profile_id=prof.id,
                            user_id=user.id,
                            worker_role="helper",
                            full_name=user.full_name,
                            email=user.email,
                            account_status=user.account_status,
                            verification_status=prof.verification_status,
                            is_available=prof.is_available,
                            city=prof.city,
                            locality=prof.locality,
                            primary_category_or_skills=list(prof.skills),
                            experience_years=prof.experience_years,
                            current_workload=prof.current_workload,
                            max_active_workload=prof.max_active_workload,
                            completed_jobs_count=prof.completed_jobs_count,
                        )
                    )
        except InvalidIdentifierError as exc:
            raise AdminValidationError(str(exc)) from exc
        except RepositoryError as exc:
            logger.error("Failed listing admin workers (%s).", type(exc).__name__)
            raise AdminDatabaseError("Failed loading worker verification queue.") from exc
        return records

    async def verify_worker_profile(
        self,
        *,
        worker_role: Literal["provider", "helper"],
        profile_id: str,
        update: AdminVerificationUpdateRequest,
    ) -> AdminWorkerRecord:
        """Update verification status on a provider or helper profile and notify worker."""
        try:
            if worker_role == "provider":
                updated = await self._providers.update_verification_status(
                    profile_id, verification_status=update.verification_status
                )
            else:
                updated = await self._helpers.update_verification_status(
                    profile_id, verification_status=update.verification_status
                )
            if updated is None:
                raise AdminNotFoundError(f"{worker_role.title()} profile was not found.")

            user = await self._users.find_by_id(updated.user_id)
            if user is None:
                raise AdminNotFoundError("Worker user account was not found.")
        except InvalidIdentifierError as exc:
            raise AdminValidationError(str(exc)) from exc
        except AdminServiceError:
            raise
        except RepositoryError as exc:
            logger.error("Verification update failed (%s).", type(exc).__name__)
            raise AdminDatabaseError("Failed updating worker verification status.") from exc

        if self._notifications is not None:
            try:
                note = f" Reason: {update.reason}" if update.reason else ""
                await self._notifications.create_notification(
                    recipient_id=user.id,
                    notification_type="verification_updated",
                    title="Verification Status Updated",
                    body=(
                        f"Your {worker_role} profile verification status is now "
                        f"'{update.verification_status}'.{note}"
                    ),
                )
            except Exception as exc:  # pragma: no cover - non-blocking alert
                logger.warning("Failed persisting verification notification (%s).", type(exc).__name__)

        skills_or_cats = (
            [updated.primary_category_key, *updated.skills]
            if worker_role == "provider"
            else list(updated.skills)
        )
        return AdminWorkerRecord(
            profile_id=updated.id,
            user_id=user.id,
            worker_role=worker_role,
            full_name=user.full_name,
            email=user.email,
            account_status=user.account_status,
            verification_status=updated.verification_status,
            is_available=updated.is_available,
            city=updated.city,
            locality=updated.locality,
            primary_category_or_skills=skills_or_cats,
            experience_years=updated.experience_years,
            current_workload=updated.current_workload,
            max_active_workload=updated.max_active_workload,
            completed_jobs_count=updated.completed_jobs_count,
        )

    async def list_users(
        self,
        *,
        role: UserRole | None = None,
        limit: int = 100,
    ) -> list[UserResponse]:
        """List safe platform user records for admin moderation."""
        try:
            return await self._users.list_users(role=role, limit=limit)
        except RepositoryError as exc:
            logger.error("Admin user listing failed (%s).", type(exc).__name__)
            raise AdminDatabaseError("Failed loading users from database.") from exc

    async def update_user_status(
        self,
        *,
        admin_user: UserResponse,
        user_id: str,
        payload: AdminUserStatusUpdateRequest,
    ) -> UserResponse:
        """Activate or suspend a non-admin user account cleanly."""
        try:
            target = await self._users.find_by_id(user_id)
        except InvalidIdentifierError as exc:
            raise AdminValidationError(str(exc)) from exc
        except RepositoryError as exc:
            raise AdminDatabaseError("Failed looking up user account.") from exc

        if target is None:
            raise AdminNotFoundError("User account was not found.")
        if target.id == admin_user.id or target.role == "admin":
            raise AdminConflictError("Admin accounts cannot be suspended via this endpoint.")

        try:
            updated = await self._users.update_account_status(
                target.id, account_status=payload.account_status
            )
        except RepositoryError as exc:
            raise AdminDatabaseError("Failed updating user status.") from exc
        if updated is None:
            raise AdminNotFoundError("User account was not found.")
        return updated
