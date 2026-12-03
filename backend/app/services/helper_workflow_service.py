"""Service layer for Customer->Helper, Provider->Helper, and Model 3 helper suitability."""

from __future__ import annotations

import logging
import math
import secrets
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..core.config import Settings, get_cached_settings
from ..repositories.base import (
    DuplicateKeyRepositoryError,
    InvalidIdentifierError,
    RepositoryError,
    utc_now,
)
from ..repositories.booking_repository import BookingCreateRecord, BookingRepository
from ..repositories.helper_application_repository import HelperApplicationRepository
from ..repositories.helper_profile_repository import (
    HelperProfileRepository,
    NearbyHelperCandidate,
)
from ..repositories.helper_requirement_repository import (
    HelperRequirementRepository,
    NearbyHelperRequirementItem,
)
from ..repositories.notification_repository import NotificationRepository
from ..repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ..repositories.user_repository import UserRepository
from ..schemas.booking import BookingResponse, BookingServiceLocation
from ..schemas.helper_application import (
    HelperApplicationMatchSnapshot,
    HelperApplicationResponse,
    HelperApplicationTransitionTargetStatus,
)
from ..schemas.helper_profile import HelperProfileResponse, HelperProfileUpdateRequest
from ..schemas.helper_requirement import (
    HelperRequirementCreateRequest,
    HelperRequirementResponse,
    HelperRequirementStatus,
)
from ..schemas.user import UserResponse
from ..schemas.worker_common import normalize_optional_text

logger = logging.getLogger(__name__)


class HelperWorkflowServiceError(RuntimeError):
    """Base error raised by ``HelperWorkflowService``."""


class HelperWorkflowValidationError(HelperWorkflowServiceError, ValueError):
    """Raised on malformed input or incompatible workflow roles."""


class HelperWorkflowAuthorizationError(HelperWorkflowServiceError):
    """Raised when the authenticated user lacks ownership/role permission."""


class HelperWorkflowNotFoundError(HelperWorkflowServiceError):
    """Raised when a target requirement, helper profile, or application is missing."""


class HelperWorkflowConflictError(HelperWorkflowServiceError):
    """Raised on duplicate applications, full capacity, overlap, or invalid transitions."""


class HelperWorkflowDatabaseError(HelperWorkflowServiceError):
    """Raised on unexpected MongoDB failures."""


class EvaluatedHelperCandidate(BaseModel):
    """Privacy-safe helper candidate enriched with deterministic + ML Model 3 score."""

    model_config = ConfigDict(extra="forbid")

    profile_id: str
    helper_id: str
    display_name: str
    skills: list[str]
    skill_keys: list[str]
    experience_years: float
    verification_status: str
    city: str
    locality: str | None = None
    location_zone: str
    distance_km: float
    is_available: bool
    current_workload: int
    max_active_workload: int
    remaining_capacity: int
    rating_average: float | None = None
    rating_count: int = 0
    deterministic_skill_match: float
    suitability_probability: float | None = None
    suitability_label: Literal[0, 1] | None = None
    suitability: Literal["Suitable", "Unsuitable"] | None = None
    explanation_factors: list[str] = Field(default_factory=list)
    model3_version: str | None = None
    evaluation_status: Literal["ml_model3_scored", "ml_unavailable_deterministic_fallback"]


class Model3HelperEvaluationResult(BaseModel):
    """Response returned when Customer/Provider evaluates nearby helpers for a requirement."""

    model_config = ConfigDict(extra="forbid")

    requirement_id: str
    workflow_type: str
    required_skill_key: str
    required_skill_label: str
    total_candidates: int
    model3_active: bool
    research_note: str
    candidates: list[EvaluatedHelperCandidate]


class HelperApplicationViewItem(BaseModel):
    """Helper application enriched cleanly with safe participant names & requirement summary."""

    model_config = ConfigDict(extra="forbid")

    application: HelperApplicationResponse
    requirement_title: str | None = None
    required_skill_label: str | None = None
    workflow_type: str | None = None
    helper_name: str | None = None
    requester_name: str | None = None
    city: str | None = None
    locality: str | None = None


class HelperApplyPayload(BaseModel):
    """Client payload when a Helper applies to a nearby requirement."""

    model_config = ConfigDict(extra="forbid")

    cover_note: str | None = None

    @field_validator("cover_note", mode="before")
    @classmethod
    def clean_note(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="cover_note", max_length=500)


class HelperInvitePayload(BaseModel):
    """Client payload when a Customer/Provider invites a specific Helper."""

    model_config = ConfigDict(extra="forbid")

    helper_id: str
    cover_note: str | None = None

    @field_validator("cover_note", mode="before")
    @classmethod
    def clean_note(cls, value: object) -> str | None:
        return normalize_optional_text(value, field_name="cover_note", max_length=500)


class HelperAvailabilityRequest(BaseModel):
    """Toggle helper availability."""

    model_config = ConfigDict(extra="forbid")

    is_available: bool


class HelperDashboardSummary(BaseModel):
    """Live MongoDB metrics shown on the Helper Dashboard."""

    model_config = ConfigDict(extra="forbid")

    nearby_open_opportunities: int
    pending_applications_or_invites: int
    active_assignments_count: int
    completed_assignments_count: int
    is_available: bool
    current_workload: int
    max_active_workload: int
    remaining_capacity: int
    verification_status: str
    rating_average: float | None = None
    rating_count: int = 0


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


def _compute_skill_match(
    *,
    required_key: str,
    additional_keys: list[str],
    helper_skill_keys: list[str],
) -> float:
    needed = [required_key, *additional_keys]
    helper_set = set(helper_skill_keys)
    matched = sum(1 for key in needed if key in helper_set)
    return round(matched / len(needed), 3) if needed else 0.0


class HelperWorkflowService:
    """Orchestrates C2H & P2H postings, Model 3 ML suitability scoring, and helper bookings."""

    def __init__(
        self,
        *,
        helper_requirement_repository: HelperRequirementRepository,
        helper_application_repository: HelperApplicationRepository,
        helper_profile_repository: HelperProfileRepository,
        provider_profile_repository: ServiceProviderProfileRepository,
        booking_repository: BookingRepository,
        user_repository: UserRepository,
        notification_repository: NotificationRepository,
        settings: Settings | None = None,
    ) -> None:
        self._reqs = helper_requirement_repository
        self._apps = helper_application_repository
        self._helpers = helper_profile_repository
        self._providers = provider_profile_repository
        self._bookings = booking_repository
        self._users = user_repository
        self._notifications = notification_repository
        self._settings = settings or get_cached_settings()

    async def _call_model3_suitability(
        self,
        *,
        required_skill_label: str,
        helper_skills: list[str],
        skill_match: float,
        distance_km: float,
        is_available: bool,
        experience_years: float,
        rating_average: float | None,
        completed_jobs_count: int,
        cancelled_jobs_count: int,
        current_workload: int,
    ) -> dict[str, object] | None:
        total_history = completed_jobs_count + cancelled_jobs_count
        cancellation_rate = (
            min(1.0, round(cancelled_jobs_count / total_history, 3)) if total_history > 0 else 0.0
        )
        rating_val = float(rating_average) if rating_average is not None else 4.0
        reliability = round(min(1.0, rating_val / 5.0), 2)

        ml_payload = {
            "required_skill": required_skill_label,
            "helper_skills": list(helper_skills),
            "skill_match": float(skill_match),
            "distance_km": round(float(distance_km), 2),
            "availability": 1 if is_available else 0,
            "experience_years": float(experience_years),
            "rating": rating_val,
            "completed_jobs": int(completed_jobs_count),
            "cancellation_rate": cancellation_rate,
            "response_time_minutes": 15.0,
            "reliability_score": reliability,
            "current_workload": int(current_workload),
        }

        target_url = f"{self._settings.ml_service_base_url}/api/v1/ml/helper-suitability/predict"
        timeout = float(getattr(self._settings, "ml_service_timeout_seconds", 5.0))
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(target_url, json=ml_payload)
        except httpx.HTTPError as exc:
            logger.warning("Model 3 ML HTTP call failed (%s).", type(exc).__name__)
            return None

        if response.status_code != 200:
            logger.warning("Model 3 ML service returned HTTP %s.", response.status_code)
            return None

        try:
            body = response.json()
            pred = body.get("prediction") or {}
            expl = body.get("explanation") or {}
            return {
                "suitability_probability": round(float(pred["suitability_probability"]), 4),
                "suitability_label": int(pred["suitability_label"]),
                "suitability": str(pred["suitability"]),
                "explanation_factors": [str(item) for item in expl.get("important_factors") or []],
                "model3_version": str(body.get("model_version") or "unknown"),
            }
        except (KeyError, TypeError, ValueError):
            return None

    async def get_helper_dashboard_summary(self, helper_user: UserResponse) -> HelperDashboardSummary:
        """Compute live MongoDB dashboard stats for an authenticated Helper."""
        if helper_user.role != "helper":
            raise HelperWorkflowAuthorizationError("Only helpers can access helper dashboard summary.")
        try:
            profile = await self._helpers.find_by_user_id(helper_user.id)
            if profile is None:
                raise HelperWorkflowNotFoundError("Helper profile not found.")
            nearby = await self._reqs.find_nearby_open_requirements(
                longitude=profile.location.coordinates[0],
                latitude=profile.location.coordinates[1],
                max_distance_km=profile.service_radius_km,
                skill_keys=profile.skill_keys,
                workflow_types=profile.preferred_workflows,
                limit=50,
            )
            apps = await self._apps.list_by_helper(helper_user.id, limit=100)
            bookings = await self._bookings.list_by_worker(helper_user.id, limit=100)
        except RepositoryError as exc:
            raise HelperWorkflowDatabaseError("Failed loading helper summary.") from exc

        pending_apps = sum(
            1 for app in apps if app.status in {"pending", "invited", "shortlisted"}
        )
        active_assignments = sum(
            1 for bk in bookings if bk.status in {"pending_acceptance", "accepted", "in_progress"}
        )
        completed_assignments = sum(1 for bk in bookings if bk.status == "completed")
        return HelperDashboardSummary(
            nearby_open_opportunities=len(nearby),
            pending_applications_or_invites=pending_apps,
            active_assignments_count=active_assignments,
            completed_assignments_count=completed_assignments,
            is_available=profile.is_available,
            current_workload=profile.current_workload,
            max_active_workload=profile.max_active_workload,
            remaining_capacity=max(0, profile.max_active_workload - profile.current_workload),
            verification_status=profile.verification_status,
            rating_average=profile.rating_average,
            rating_count=profile.rating_count,
        )

    async def get_helper_profile(self, helper_user: UserResponse) -> HelperProfileResponse:
        if helper_user.role != "helper":
            raise HelperWorkflowAuthorizationError("Only helpers can view their helper profile.")
        profile = await self._helpers.find_by_user_id(helper_user.id)
        if profile is None:
            raise HelperWorkflowNotFoundError("Helper profile not found.")
        return profile

    async def update_helper_profile(
        self, helper_user: UserResponse, payload: HelperProfileUpdateRequest
    ) -> HelperProfileResponse:
        if helper_user.role != "helper":
            raise HelperWorkflowAuthorizationError("Only helpers can update their helper profile.")
        updated = await self._helpers.update_profile_by_user_id(helper_user.id, payload)
        if updated is None:
            raise HelperWorkflowNotFoundError("Helper profile not found.")
        return updated

    async def toggle_helper_availability(
        self, helper_user: UserResponse, *, is_available: bool
    ) -> HelperProfileResponse:
        if helper_user.role != "helper":
            raise HelperWorkflowAuthorizationError("Only helpers can update availability.")
        updated = await self._helpers.set_availability_by_user_id(
            helper_user.id, is_available=is_available
        )
        if updated is None:
            raise HelperWorkflowNotFoundError("Helper profile not found.")
        return updated

    async def create_requirement(
        self, actor: UserResponse, payload: HelperRequirementCreateRequest
    ) -> HelperRequirementResponse:
        """Create a customer_to_helper or provider_to_helper posting with strict role checks."""
        if payload.workflow_type == "customer_to_helper" and actor.role != "customer":
            raise HelperWorkflowAuthorizationError(
                "Only customers may create customer_to_helper requirements."
            )
        if payload.workflow_type == "provider_to_helper" and actor.role != "provider":
            raise HelperWorkflowAuthorizationError(
                "Only service providers may create provider_to_helper requirements."
            )

        if payload.parent_booking_id is not None:
            parent_booking = await self._bookings.find_by_id(payload.parent_booking_id)
            if parent_booking is None:
                raise HelperWorkflowNotFoundError("Referenced parent booking was not found.")
            if parent_booking.worker_id != actor.id:
                raise HelperWorkflowAuthorizationError(
                    "You may only attach parent bookings where you are the assigned provider."
                )

        assert actor.role in {"customer", "provider"}
        try:
            return await self._reqs.create_requirement(actor.id, actor.role, payload)
        except InvalidIdentifierError as exc:
            raise HelperWorkflowValidationError(str(exc)) from exc
        except RepositoryError as exc:
            logger.error("Failed creating helper requirement (%s).", type(exc).__name__)
            raise HelperWorkflowDatabaseError("Failed creating helper requirement.") from exc

    async def list_my_requirements(
        self,
        actor: UserResponse,
        *,
        status_filter: HelperRequirementStatus | None = None,
        limit: int = 50,
    ) -> list[HelperRequirementResponse]:
        if actor.role not in {"customer", "provider"}:
            raise HelperWorkflowAuthorizationError(
                "Only customers and service providers own helper requirements."
            )
        try:
            return await self._reqs.list_by_requester(
                actor.id, status=status_filter, limit=limit
            )
        except RepositoryError as exc:
            raise HelperWorkflowDatabaseError("Failed listing your helper requirements.") from exc

    async def find_nearby_open_requirements(
        self,
        helper_user: UserResponse,
        *,
        max_distance_km: float = 25.0,
        limit: int = 50,
    ) -> list[NearbyHelperRequirementItem]:
        if helper_user.role != "helper":
            raise HelperWorkflowAuthorizationError("Only helpers can browse nearby open jobs.")
        profile = await self._helpers.find_by_user_id(helper_user.id)
        if profile is None:
            raise HelperWorkflowNotFoundError("Helper profile not found.")
        try:
            return await self._reqs.find_nearby_open_requirements(
                longitude=profile.location.coordinates[0],
                latitude=profile.location.coordinates[1],
                max_distance_km=max_distance_km,
                skill_keys=profile.skill_keys,
                workflow_types=profile.preferred_workflows,
                limit=limit,
            )
        except RepositoryError as exc:
            raise HelperWorkflowDatabaseError("Failed querying nearby helper requirements.") from exc

    async def evaluate_helpers_with_model3(
        self,
        actor: UserResponse,
        *,
        requirement_id: str,
        max_distance_km: float = 25.0,
    ) -> Model3HelperEvaluationResult:
        """Filter eligible verified helpers via geo query and evaluate with ML Model 3."""
        try:
            req = await self._reqs.find_by_id(requirement_id)
        except InvalidIdentifierError as exc:
            raise HelperWorkflowValidationError(str(exc)) from exc
        except RepositoryError as exc:
            raise HelperWorkflowDatabaseError("Failed loading requirement.") from exc

        if req is None:
            raise HelperWorkflowNotFoundError("Helper requirement was not found.")
        if req.requester_id != actor.id:
            raise HelperWorkflowAuthorizationError(
                "You can only evaluate helpers for your own requirements."
            )

        candidates: list[NearbyHelperCandidate] = await self._helpers.find_nearby_available_helpers(
            skill_key=req.required_skill_key,  # type: ignore[arg-type]
            workflow_type=req.workflow_type,
            longitude=req.location.coordinates[0],
            latitude=req.location.coordinates[1],
            max_distance_km=max_distance_km,
            verification_status="verified",
            available_only=True,
            limit=20,
        )

        evaluated: list[EvaluatedHelperCandidate] = []
        any_ml_scored = False

        for cand in candidates[:12]:
            user_doc = await self._users.find_by_id(cand.user_id)
            if user_doc is None or user_doc.account_status != "active":
                continue

            det_skill_match = _compute_skill_match(
                required_key=req.required_skill_key,
                additional_keys=req.additional_skill_keys,
                helper_skill_keys=list(cand.skill_keys),
            )
            ml_res = await self._call_model3_suitability(
                required_skill_label=req.required_skill_label,
                helper_skills=list(cand.skills),
                skill_match=det_skill_match,
                distance_km=cand.distance_km,
                is_available=cand.is_available,
                experience_years=cand.experience_years,
                rating_average=cand.rating_average,
                completed_jobs_count=cand.completed_jobs_count,
                cancelled_jobs_count=cand.cancelled_jobs_count,
                current_workload=cand.current_workload,
            )
            if ml_res is not None:
                any_ml_scored = True

            evaluated.append(
                EvaluatedHelperCandidate(
                    profile_id=cand.id,
                    helper_id=cand.user_id,
                    display_name=user_doc.full_name,
                    skills=list(cand.skills),
                    skill_keys=list(cand.skill_keys),
                    experience_years=cand.experience_years,
                    verification_status=cand.verification_status,
                    city=cand.city,
                    locality=cand.locality,
                    location_zone=cand.location_zone,
                    distance_km=round(float(cand.distance_km), 2),
                    is_available=cand.is_available,
                    current_workload=cand.current_workload,
                    max_active_workload=cand.max_active_workload,
                    remaining_capacity=max(0, cand.max_active_workload - cand.current_workload),
                    rating_average=cand.rating_average,
                    rating_count=cand.rating_count,
                    deterministic_skill_match=det_skill_match,
                    suitability_probability=(
                        ml_res["suitability_probability"] if ml_res is not None else None  # type: ignore[arg-type]
                    ),
                    suitability_label=(
                        ml_res["suitability_label"] if ml_res is not None else None  # type: ignore[arg-type]
                    ),
                    suitability=(
                        ml_res["suitability"] if ml_res is not None else None  # type: ignore[arg-type]
                    ),
                    explanation_factors=(
                        list(ml_res["explanation_factors"]) if ml_res is not None else []  # type: ignore[arg-type]
                    ),
                    model3_version=(
                        ml_res["model3_version"] if ml_res is not None else None  # type: ignore[arg-type]
                    ),
                    evaluation_status=(
                        "ml_model3_scored"
                        if ml_res is not None
                        else "ml_unavailable_deterministic_fallback"
                    ),
                )
            )

        evaluated.sort(
            key=lambda item: (
                -(item.suitability_probability if item.suitability_probability is not None else -1.0),
                -item.deterministic_skill_match,
                item.distance_km,
            )
        )

        return Model3HelperEvaluationResult(
            requirement_id=req.id,
            workflow_type=req.workflow_type,
            required_skill_key=req.required_skill_key,
            required_skill_label=req.required_skill_label,
            total_candidates=len(evaluated),
            model3_active=any_ml_scored,
            research_note=(
                "Preliminary Model 3 Random Forest suitability evaluation trained on synthetic data; "
                "final helper hiring always remains human-controlled."
            ),
            candidates=evaluated,
        )

    async def apply_to_requirement(
        self,
        helper_user: UserResponse,
        *,
        requirement_id: str,
        payload: HelperApplyPayload,
    ) -> HelperApplicationResponse:
        """Allow an authenticated verified helper to apply to an open requirement."""
        if helper_user.role != "helper":
            raise HelperWorkflowAuthorizationError("Only helper accounts may apply to requirements.")

        try:
            req = await self._reqs.find_by_id(requirement_id)
            profile = await self._helpers.find_by_user_id(helper_user.id)
        except InvalidIdentifierError as exc:
            raise HelperWorkflowValidationError(str(exc)) from exc
        except RepositoryError as exc:
            raise HelperWorkflowDatabaseError("Failed checking requirement eligibility.") from exc

        if req is None:
            raise HelperWorkflowNotFoundError("Helper requirement was not found.")
        if req.requester_id == helper_user.id:
            raise HelperWorkflowConflictError("You cannot apply to your own requirement.")
        if req.status not in {"open", "partially_filled"} or req.filled_workers_count >= req.number_of_workers:
            raise HelperWorkflowConflictError("This requirement is no longer accepting applications.")

        if profile is None:
            raise HelperWorkflowNotFoundError("Helper profile was not found.")
        if profile.verification_status != "verified":
            raise HelperWorkflowConflictError(
                "Only verified helpers can apply to customer or provider requirements."
            )
        if not profile.is_available:
            raise HelperWorkflowConflictError("Turn your availability ON before applying.")

        existing = await self._apps.find_by_requirement_and_helper(req.id, helper_user.id)
        if existing is not None:
            raise HelperWorkflowConflictError("You have already applied or been invited to this requirement.")

        dist_km = _haversine_km(
            req.location.coordinates[0],
            req.location.coordinates[1],
            profile.location.coordinates[0],
            profile.location.coordinates[1],
        )
        skill_match = _compute_skill_match(
            required_key=req.required_skill_key,
            additional_keys=req.additional_skill_keys,
            helper_skill_keys=list(profile.skill_keys),
        )
        ml_res = await self._call_model3_suitability(
            required_skill_label=req.required_skill_label,
            helper_skills=list(profile.skills),
            skill_match=skill_match,
            distance_km=min(100.0, dist_km),
            is_available=profile.is_available,
            experience_years=profile.experience_years,
            rating_average=profile.rating_average,
            completed_jobs_count=profile.completed_jobs_count,
            cancelled_jobs_count=profile.cancelled_jobs_count,
            current_workload=profile.current_workload,
        )
        snapshot = HelperApplicationMatchSnapshot(
            deterministic_skill_match=skill_match,
            distance_km=min(100.0, round(dist_km, 2)),
            suitability_probability=(
                ml_res["suitability_probability"] if ml_res is not None else None  # type: ignore[arg-type]
            ),
            suitability_label=(
                ml_res["suitability_label"] if ml_res is not None else None  # type: ignore[arg-type]
            ),
            explanation_factors=(
                list(ml_res["explanation_factors"]) if ml_res is not None else []  # type: ignore[arg-type]
            ),
            model3_version=(
                ml_res["model3_version"] if ml_res is not None else None  # type: ignore[arg-type]
            ),
        )

        try:
            created = await self._apps.create_application(
                requirement_id=req.id,
                requester_id=req.requester_id,
                helper_id=helper_user.id,
                helper_profile_id=profile.id,
                initiator_type="helper_applied",
                status="pending",
                cover_note=payload.cover_note,
                match_snapshot=snapshot,
            )
        except DuplicateKeyRepositoryError as exc:
            raise HelperWorkflowConflictError("Duplicate application detected.") from exc
        except RepositoryError as exc:
            raise HelperWorkflowDatabaseError("Failed saving helper application.") from exc

        try:
            await self._notifications.create_notification(
                recipient_id=req.requester_id,
                notification_type="application_received",
                title="New Helper Application",
                body=f"{helper_user.full_name} applied to '{req.title}'.",
                reference_type="helper_application",
                reference_id=created.id,
            )
        except RepositoryError:
            pass
        return created

    async def invite_helper(
        self,
        actor: UserResponse,
        *,
        requirement_id: str,
        payload: HelperInvitePayload,
    ) -> HelperApplicationResponse:
        """Allow Customer/Provider requirement owner to invite an eligible helper."""
        try:
            req = await self._reqs.find_by_id(requirement_id)
            helper_user = await self._users.find_by_id(payload.helper_id)
            helper_profile = await self._helpers.find_by_user_id(payload.helper_id)
        except InvalidIdentifierError as exc:
            raise HelperWorkflowValidationError(str(exc)) from exc
        except RepositoryError as exc:
            raise HelperWorkflowDatabaseError("Failed validating helper invitation.") from exc

        if req is None:
            raise HelperWorkflowNotFoundError("Helper requirement was not found.")
        if req.requester_id != actor.id:
            raise HelperWorkflowAuthorizationError("Only the requirement owner may invite helpers.")
        if req.status not in {"open", "partially_filled"} or req.filled_workers_count >= req.number_of_workers:
            raise HelperWorkflowConflictError("Requirement has no remaining open slots.")

        if helper_user is None or helper_user.role != "helper" or helper_user.account_status != "active":
            raise HelperWorkflowNotFoundError("Invited helper account is unavailable.")
        if helper_profile is None or helper_profile.verification_status != "verified":
            raise HelperWorkflowConflictError("Only verified helpers may be invited.")

        existing = await self._apps.find_by_requirement_and_helper(req.id, helper_user.id)
        if existing is not None:
            raise HelperWorkflowConflictError("Helper already has an application or invitation for this requirement.")

        dist_km = _haversine_km(
            req.location.coordinates[0],
            req.location.coordinates[1],
            helper_profile.location.coordinates[0],
            helper_profile.location.coordinates[1],
        )
        skill_match = _compute_skill_match(
            required_key=req.required_skill_key,
            additional_keys=req.additional_skill_keys,
            helper_skill_keys=list(helper_profile.skill_keys),
        )
        snapshot = HelperApplicationMatchSnapshot(
            deterministic_skill_match=skill_match,
            distance_km=min(100.0, round(dist_km, 2)),
        )

        try:
            created = await self._apps.create_application(
                requirement_id=req.id,
                requester_id=req.requester_id,
                helper_id=helper_user.id,
                helper_profile_id=helper_profile.id,
                initiator_type="requester_invited",
                status="invited",
                cover_note=payload.cover_note,
                match_snapshot=snapshot,
            )
        except DuplicateKeyRepositoryError as exc:
            raise HelperWorkflowConflictError("Duplicate invitation detected.") from exc

        try:
            await self._notifications.create_notification(
                recipient_id=helper_user.id,
                notification_type="invitation_received",
                title="Helper Job Invitation",
                body=f"{actor.full_name} invited you to '{req.title}'.",
                reference_type="helper_application",
                reference_id=created.id,
            )
        except RepositoryError:
            pass
        return created

    async def list_applications_for_requirement(
        self, actor: UserResponse, *, requirement_id: str
    ) -> list[HelperApplicationViewItem]:
        try:
            req = await self._reqs.find_by_id(requirement_id)
        except InvalidIdentifierError as exc:
            raise HelperWorkflowValidationError(str(exc)) from exc
        if req is None:
            raise HelperWorkflowNotFoundError("Helper requirement was not found.")
        if req.requester_id != actor.id:
            raise HelperWorkflowAuthorizationError(
                "Only the requirement owner can view applicants."
            )

        apps = await self._apps.list_by_requirement(req.id, limit=50)
        items: list[HelperApplicationViewItem] = []
        for app in apps:
            helper_user = await self._users.find_by_id(app.helper_id)
            items.append(
                HelperApplicationViewItem(
                    application=app,
                    requirement_title=req.title,
                    required_skill_label=req.required_skill_label,
                    workflow_type=req.workflow_type,
                    helper_name=helper_user.full_name if helper_user else None,
                    requester_name=actor.full_name,
                    city=req.address.city,
                    locality=req.address.locality,
                )
            )
        return items

    async def list_my_applications(
        self, helper_user: UserResponse
    ) -> list[HelperApplicationViewItem]:
        if helper_user.role != "helper":
            raise HelperWorkflowAuthorizationError("Only helpers can view their applications.")
        apps = await self._apps.list_by_helper(helper_user.id, limit=50)
        items: list[HelperApplicationViewItem] = []
        for app in apps:
            req = await self._reqs.find_by_id(app.requirement_id)
            requester = await self._users.find_by_id(app.requester_id)
            items.append(
                HelperApplicationViewItem(
                    application=app,
                    requirement_title=req.title if req else None,
                    required_skill_label=req.required_skill_label if req else None,
                    workflow_type=req.workflow_type if req else None,
                    helper_name=helper_user.full_name,
                    requester_name=requester.full_name if requester else None,
                    city=req.address.city if req else None,
                    locality=req.address.locality if req else None,
                )
            )
        return items

    async def transition_application(
        self,
        actor: UserResponse,
        *,
        application_id: str,
        target_status: HelperApplicationTransitionTargetStatus,
    ) -> HelperApplicationResponse:
        """Transition helper application/invitation status and atomically create C2H/P2H booking on accept."""
        try:
            app = await self._apps.find_by_id(application_id)
        except InvalidIdentifierError as exc:
            raise HelperWorkflowValidationError(str(exc)) from exc
        if app is None:
            raise HelperWorkflowNotFoundError("Helper application was not found.")

        is_helper = actor.id == app.helper_id and actor.role == "helper"
        is_requester = actor.id == app.requester_id and actor.role in {"customer", "provider"}
        if not (is_helper or is_requester):
            raise HelperWorkflowAuthorizationError("You do not have permission on this application.")

        req = await self._reqs.find_by_id(app.requirement_id)
        if req is None:
            raise HelperWorkflowNotFoundError("Parent helper requirement not found.")

        if target_status == "withdrawn":
            if not is_helper or app.status not in {"pending", "shortlisted"}:
                raise HelperWorkflowConflictError("Only helper can withdraw pending/shortlisted applications.")
            updated = await self._apps.update_status_conditionally(
                app.id, expected_statuses=["pending", "shortlisted"], new_status="withdrawn"
            )
            if updated is None:
                raise HelperWorkflowConflictError("Application status changed concurrently.")
            return updated

        if target_status == "shortlisted":
            if not is_requester or app.status != "pending":
                raise HelperWorkflowConflictError("Only requirement owner can shortlist pending applications.")
            updated = await self._apps.update_status_conditionally(
                app.id, expected_statuses=["pending"], new_status="shortlisted"
            )
            if updated is None:
                raise HelperWorkflowConflictError("Application status changed concurrently.")
            return updated

        if target_status == "rejected":
            if is_helper and app.status == "invited":
                updated = await self._apps.update_status_conditionally(
                    app.id, expected_statuses=["invited"], new_status="rejected"
                )
            elif is_requester and app.status in {"pending", "shortlisted"}:
                updated = await self._apps.update_status_conditionally(
                    app.id, expected_statuses=["pending", "shortlisted"], new_status="rejected"
                )
            else:
                raise HelperWorkflowConflictError("Invalid reject transition for current role/status.")
            if updated is None:
                raise HelperWorkflowConflictError("Application status changed concurrently.")
            return updated

        if target_status == "cancelled":
            if not is_requester or app.status not in {"pending", "invited", "shortlisted"}:
                raise HelperWorkflowConflictError("Only requirement owner can cancel unaccepted applications.")
            updated = await self._apps.update_status_conditionally(
                app.id, expected_statuses=["pending", "invited", "shortlisted"], new_status="cancelled"
            )
            if updated is None:
                raise HelperWorkflowConflictError("Application status changed concurrently.")
            return updated

        if target_status != "accepted":
            raise HelperWorkflowValidationError(f"Unsupported transition target '{target_status}'.")

        # Accepting creates an accepted Booking and occupies 1 requirement slot + 1 helper workload slot.
        if is_requester and app.status not in {"pending", "shortlisted"}:
            raise HelperWorkflowConflictError("Requester can only accept pending or shortlisted applications.")
        if is_helper and app.status != "invited":
            raise HelperWorkflowConflictError("Helper can only accept an invitation sent by a requester.")

        overlap = await self._bookings.has_overlapping_active_booking(
            app.helper_id,
            scheduled_start=req.scheduled_start,
            scheduled_end=req.scheduled_end,
        )
        if overlap:
            raise HelperWorkflowConflictError("Helper already has an overlapping active booking.")

        reserved_helper = await self._helpers.increment_workload_conditionally(app.helper_id)
        if reserved_helper is None:
            raise HelperWorkflowConflictError(
                "Helper is currently unavailable, unverified, or at maximum workload."
            )

        updated_req = await self._reqs.increment_filled_workers_conditionally(req.id)
        if updated_req is None:
            await self._helpers.decrement_workload_safely(app.helper_id)
            raise HelperWorkflowConflictError("All helper slots for this requirement are already filled.")

        now = utc_now()
        code_prefix = "C2H" if req.workflow_type == "customer_to_helper" else "P2H"
        booking_code = f"BK-{code_prefix}-{secrets.token_hex(4).upper()}"
        booking_record = BookingCreateRecord(
            booking_code=booking_code,
            workflow_type=req.workflow_type,
            helper_requirement_id=req.id,
            helper_application_id=app.id,
            parent_booking_id=req.parent_booking_id,
            requester_id=req.requester_id,
            requester_role=req.requester_role,
            worker_id=app.helper_id,
            worker_role="helper",
            worker_profile_id=app.helper_profile_id,
            canonical_category_key=req.required_skill_key,
            scheduled_start=req.scheduled_start,
            scheduled_end=req.scheduled_end,
            expected_duration_hours=req.expected_duration_hours,
            service_location=BookingServiceLocation(
                location=req.location,
                city=req.address.city,
                locality=req.address.locality,
                location_zone=req.address.location_zone,
                address_unlocked=True,
            ),
            status="accepted",
            changed_by=actor.id,
            initial_reason=f"Accepted helper application for '{req.title}'.",
            responded_at=now,
            idempotency_key=f"helper-app-{app.id}",
        )

        created_booking: BookingResponse = await self._bookings.create_booking(booking_record)
        updated_app = await self._apps.update_status_conditionally(
            app.id,
            expected_statuses=[app.status],
            new_status="accepted",
            booking_id=created_booking.id,
        )
        if updated_app is None:
            await self._helpers.decrement_workload_safely(app.helper_id)
            raise HelperWorkflowConflictError("Application status changed concurrently before booking bind.")

        try:
            await self._notifications.create_notification(
                recipient_id=app.helper_id if is_requester else app.requester_id,
                notification_type="booking_accepted",
                title="Helper Assignment Confirmed",
                body=(
                    f"Booking {created_booking.booking_code} is confirmed for '{req.title}' "
                    f"in {req.address.city}."
                ),
                reference_type="booking",
                reference_id=created_booking.id,
            )
        except RepositoryError:
            pass
        return updated_app
