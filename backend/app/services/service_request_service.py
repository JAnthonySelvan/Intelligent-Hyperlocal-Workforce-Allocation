"""Service layer for customer_to_provider service request intake and Model 1 classification."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any, Literal

import httpx
from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from ..core.config import Settings, get_cached_settings
from ..repositories.base import InvalidIdentifierError, RepositoryError, utc_now
from ..repositories.service_category_repository import ServiceCategoryRepository
from ..repositories.service_request_repository import ServiceRequestRepository
from ..repositories.user_repository import UserRepository
from ..schemas.service_category import ServiceCategoryResponse
from ..schemas.service_request import (
    CUSTOMER_TO_PROVIDER_KEY_TO_LABEL,
    Model1ClassificationStatus,
    Model1PredictedCategory,
    ServiceRequestCreateRequest,
    ServiceRequestMLClassification,
    ServiceRequestResponse,
    WorkflowType,
)
from ..schemas.user import UserResponse
from ..schemas.worker_common import (
    ensure_finite_float,
    normalize_required_text,
    reject_bool_numeric,
)

logger = logging.getLogger(__name__)

# Phase B Step 2 approved Model 1 label -> canonical customer_to_provider key mapping.
# Note: "Helper" and "Out-of-Scope" are intentionally excluded because neither may enter c2p.
MODEL1_TO_C2P_CATEGORY_KEY: dict[str, str] = {
    "Electrician": "electrician",
    "Plumber": "plumber",
    "Carpenter": "carpenter",
    "Painter": "painter",
    "AC Technician": "ac_technician",
    "Cleaning": "cleaning_service",
}

IntakeOutcomeStatus = Literal["open", "needs_clarification", "out_of_scope"]


class ServiceRequestServiceError(RuntimeError):
    """Base service-layer exception for service request intake failures."""


class CustomerAuthorizationError(ServiceRequestServiceError):
    """Raised when customer identity is missing, invalid, inactive, or unauthorized."""


class MLServiceUnavailableError(ServiceRequestServiceError):
    """Raised when Model 1 HTTP endpoint times out, is unreachable, or returns non-200."""


class InvalidMLResponseError(ServiceRequestServiceError):
    """Raised when Model 1 returns malformed JSON or violates its response contract."""


class CategoryMappingError(ServiceRequestServiceError):
    """Raised when a classified label fails canonical taxonomy or catalog verification."""


class RequestValidationError(ServiceRequestServiceError, ValueError):
    """Raised when the incoming service request fails workflow or schema validation."""


class RequestPersistenceError(ServiceRequestServiceError):
    """Raised when persisting a validated service request fails unexpectedly."""


class _Model1ClassificationHttpResponse(BaseModel):
    """Strict validator matching ``ml-service/app/schemas/classification_schema.py``."""

    model_config = ConfigDict(extra="ignore")

    success: bool
    predicted_category: Model1PredictedCategory
    confidence: float = Field(..., ge=0.0, le=1.0)
    probabilities: dict[str, float]
    status: Model1ClassificationStatus
    needs_clarification: bool
    secondary_categories: list[str] = Field(default_factory=list)
    clarification_reason: str | None = None
    model_version: str

    @field_validator("success", "needs_clarification", mode="before")
    @classmethod
    def require_bool_flags(cls, value: object) -> bool:
        if not isinstance(value, bool):
            raise TypeError("Boolean flag must be an explicit JSON boolean.")
        return value

    @field_validator("confidence", mode="before")
    @classmethod
    def reject_bool_confidence(cls, value: object) -> object:
        return reject_bool_numeric(value)

    @field_validator("confidence")
    @classmethod
    def check_finite_confidence(cls, value: float) -> float:
        checked = ensure_finite_float(value)
        assert checked is not None
        return checked

    @field_validator("probabilities")
    @classmethod
    def check_probabilities(cls, value: dict[str, float]) -> dict[str, float]:
        if not value:
            raise ValueError("probabilities cannot be empty.")
        for label, score in value.items():
            if isinstance(score, bool) or not isinstance(score, (int, float)):
                raise TypeError(f"Probability for '{label}' must be numeric.")
            checked = ensure_finite_float(float(score))
            assert checked is not None
            if checked < 0.0 or checked > 1.0:
                raise ValueError(f"Probability for '{label}' must be within [0.0, 1.0].")
        return value

    @field_validator("model_version", mode="before")
    @classmethod
    def check_model_version(cls, value: object) -> str:
        return normalize_required_text(
            value, field_name="model_version", min_length=1, max_length=50
        )


class ServiceRequestIntakeResult(BaseModel):
    """Typed Pydantic service result for customer_to_provider request intake."""

    model_config = ConfigDict(extra="forbid")

    persisted: bool
    status: IntakeOutcomeStatus
    workflow_type: WorkflowType
    recommended_workflow: WorkflowType | None = None
    requires_clarification: bool
    matching_allowed: bool
    canonical_category_key: str | None = None
    selected_service_category: str | None = None
    secondary_categories: list[str] = Field(default_factory=list)
    clarification_reason: str | None = None
    ml_classification: ServiceRequestMLClassification | None = None
    service_request: ServiceRequestResponse | None = None


class ServiceRequestService:
    """Orchestrates customer validation, Model 1 triage, taxonomy mapping, and persistence."""

    def __init__(
        self,
        *,
        user_repository: UserRepository,
        service_category_repository: ServiceCategoryRepository,
        service_request_repository: ServiceRequestRepository,
        settings: Settings | None = None,
        ml_http_client: Any | None = None,
        ml_timeout_seconds: float = 5.0,
    ) -> None:
        self._users = user_repository
        self._categories = service_category_repository
        self._requests = service_request_repository
        self._settings = settings or get_cached_settings()
        self._ml_http_client = ml_http_client
        self._ml_timeout_seconds = ml_timeout_seconds

    @property
    def classify_endpoint_url(self) -> str:
        base_url = self._settings.ml_service_base_url.rstrip("/")
        return f"{base_url}/api/ml/classify"

    async def _validate_customer(self, customer_id: str | ObjectId) -> UserResponse:
        if isinstance(customer_id, ObjectId):
            normalized_id: str | ObjectId = customer_id
        elif isinstance(customer_id, str) and customer_id.strip():
            normalized_id = customer_id.strip()
        else:
            raise CustomerAuthorizationError("Authenticated customer identifier is required.")
        try:
            user = await self._users.find_by_id(normalized_id, include_deleted=False)
        except InvalidIdentifierError as exc:
            raise CustomerAuthorizationError("Invalid authenticated customer identifier.") from exc
        except RepositoryError as exc:
            raise RequestPersistenceError(
                "Unable to verify authenticated customer account."
            ) from exc

        if user is None:
            raise CustomerAuthorizationError("Authenticated customer account was not found.")
        if user.role != "customer":
            raise CustomerAuthorizationError(
                "Only authenticated customer accounts may submit customer service requests."
            )
        if user.account_status != "active" or user.deleted_at is not None:
            raise CustomerAuthorizationError("Customer account is not active.")
        return user

    async def _post_model1_classification(self, request_text: str) -> dict[str, Any]:
        endpoint = self.classify_endpoint_url
        try:
            if self._ml_http_client is not None:
                response = await self._ml_http_client.post(
                    endpoint,
                    json={"request_text": request_text},
                )
            else:
                async with httpx.AsyncClient(timeout=self._ml_timeout_seconds) as client:
                    response = await client.post(
                        endpoint,
                        json={"request_text": request_text},
                    )
        except httpx.TimeoutException as exc:
            logger.warning("Model 1 classification request timed out (%s).", type(exc).__name__)
            raise MLServiceUnavailableError(
                "Service classification service timed out. Please try again."
            ) from exc
        except httpx.HTTPError as exc:
            logger.warning(
                "Model 1 classification request failed (%s).",
                type(exc).__name__,
            )
            raise MLServiceUnavailableError(
                "Service classification service is currently unavailable."
            ) from exc

        status_code = getattr(response, "status_code", None)
        if status_code != 200:
            logger.warning("Model 1 classification endpoint returned HTTP %s.", status_code)
            raise MLServiceUnavailableError(
                f"Service classification service returned unexpected status ({status_code})."
            )

        try:
            payload = response.json()
        except ValueError as exc:
            logger.warning("Model 1 response could not be parsed as JSON.")
            raise InvalidMLResponseError("Classification service returned invalid JSON.") from exc

        if not isinstance(payload, dict):
            raise InvalidMLResponseError("Classification response JSON must be an object.")
        return payload

    async def _classify_request_text(
        self, request_text: str
    ) -> tuple[_Model1ClassificationHttpResponse, ServiceRequestMLClassification]:
        raw_payload = await self._post_model1_classification(request_text)
        try:
            parsed = _Model1ClassificationHttpResponse.model_validate(raw_payload)
        except (ValidationError, TypeError) as exc:
            logger.warning("Model 1 response failed schema validation.")
            raise InvalidMLResponseError(
                "Classification service returned an invalid response structure."
            ) from exc

        if not parsed.success:
            raise InvalidMLResponseError(
                "Classification service reported an unsuccessful prediction response."
            )

        try:
            ml_snapshot = ServiceRequestMLClassification(
                predicted_category=parsed.predicted_category,
                confidence=parsed.confidence,
                probabilities=parsed.probabilities,
                status=parsed.status,
                needs_clarification=parsed.needs_clarification,
                secondary_categories=parsed.secondary_categories,
                clarification_reason=parsed.clarification_reason,
                model_version=parsed.model_version,
                classified_at=utc_now(),
            )
        except ValidationError as exc:
            raise InvalidMLResponseError(
                "Classification snapshot failed domain schema validation."
            ) from exc

        return parsed, ml_snapshot

    async def _verify_active_provider_category(
        self,
        canonical_key: str,
        *,
        expected_model1_label: str | None = None,
    ) -> ServiceCategoryResponse:
        try:
            category = await self._categories.find_by_canonical_key(
                canonical_key,
                active_only=True,
            )
        except RepositoryError as exc:
            raise RequestPersistenceError(
                f"Failed to validate service category '{canonical_key}'."
            ) from exc

        if category is None or not category.is_active:
            raise CategoryMappingError(
                f"Service category '{canonical_key}' is missing or inactive in catalog."
            )
        if category.worker_type != "service_provider":
            raise CategoryMappingError(
                f"Category '{canonical_key}' is not a skilled service provider category."
            )
        if "customer_to_provider" not in category.supported_workflows:
            raise CategoryMappingError(
                f"Category '{canonical_key}' does not support 'customer_to_provider'."
            )
        expected_display = CUSTOMER_TO_PROVIDER_KEY_TO_LABEL.get(canonical_key)
        if expected_display is None or category.display_name != expected_display:
            raise CategoryMappingError(
                f"Category '{canonical_key}' display label mismatches canonical taxonomy."
            )
        if (
            expected_model1_label is not None
            and category.model1_label is not None
            and category.model1_label != expected_model1_label
        ):
            raise CategoryMappingError(
                f"Catalog category '{canonical_key}' does not match Model 1 label '{expected_model1_label}'."
            )
        return category

    async def create_customer_to_provider_request(
        self,
        *,
        customer_id: str | ObjectId,
        payload: ServiceRequestCreateRequest | Mapping[str, Any],
    ) -> ServiceRequestIntakeResult:
        """Validate customer, run Model 1 triage when needed, map taxonomy, and persist safely."""
        if isinstance(payload, ServiceRequestCreateRequest):
            validated_payload = payload
        else:
            try:
                validated_payload = ServiceRequestCreateRequest.model_validate(payload)
            except ValidationError as exc:
                raise RequestValidationError("Invalid service request payload.") from exc

        if validated_payload.workflow_type != "customer_to_provider":
            raise RequestValidationError(
                "ServiceRequestService only handles 'customer_to_provider' requests."
            )

        customer = await self._validate_customer(customer_id)

        ml_snapshot: ServiceRequestMLClassification | None = None
        if validated_payload.canonical_category_key is None:
            if validated_payload.request_text is None:
                raise RequestValidationError(
                    "request_text is required when canonical_category_key is not provided."
                )

            parsed_ml, ml_snapshot = await self._classify_request_text(
                validated_payload.request_text
            )

            if (
                parsed_ml.status == "out_of_scope"
                or parsed_ml.predicted_category == "Out-of-Scope"
            ):
                return ServiceRequestIntakeResult(
                    persisted=False,
                    status="out_of_scope",
                    workflow_type="customer_to_provider",
                    recommended_workflow=None,
                    requires_clarification=True,
                    matching_allowed=False,
                    secondary_categories=parsed_ml.secondary_categories,
                    clarification_reason=(
                        parsed_ml.clarification_reason
                        or "Request falls outside supported home-service provider categories."
                    ),
                    ml_classification=ml_snapshot,
                    service_request=None,
                )

            if (
                parsed_ml.needs_clarification
                or parsed_ml.status in {"ambiguous", "potential_multi_service"}
            ):
                return ServiceRequestIntakeResult(
                    persisted=False,
                    status="needs_clarification",
                    workflow_type="customer_to_provider",
                    recommended_workflow=None,
                    requires_clarification=True,
                    matching_allowed=False,
                    secondary_categories=parsed_ml.secondary_categories,
                    clarification_reason=(
                        parsed_ml.clarification_reason
                        or "Request requires customer clarification before provider matching."
                    ),
                    ml_classification=ml_snapshot,
                    service_request=None,
                )

            if parsed_ml.predicted_category == "Helper":
                return ServiceRequestIntakeResult(
                    persisted=False,
                    status="needs_clarification",
                    workflow_type="customer_to_provider",
                    recommended_workflow="customer_to_helper",
                    requires_clarification=True,
                    matching_allowed=False,
                    secondary_categories=parsed_ml.secondary_categories,
                    clarification_reason=(
                        "Generic 'Helper' prediction requires explicit selection of a canonical "
                        "helper task under the 'customer_to_helper' workflow."
                    ),
                    ml_classification=ml_snapshot,
                    service_request=None,
                )

            mapped_key = MODEL1_TO_C2P_CATEGORY_KEY.get(parsed_ml.predicted_category)
            if mapped_key is None:
                raise CategoryMappingError(
                    f"Unsupported Model 1 category '{parsed_ml.predicted_category}' for customer_to_provider."
                )

            category = await self._verify_active_provider_category(
                mapped_key,
                expected_model1_label=parsed_ml.predicted_category,
            )
            payload_for_persistence = ServiceRequestCreateRequest(
                **validated_payload.model_dump(
                    exclude={"canonical_category_key", "selected_service_category"}
                ),
                canonical_category_key=category.canonical_key,
                selected_service_category=category.display_name,
            )
        else:
            category = await self._verify_active_provider_category(
                validated_payload.canonical_category_key
            )
            payload_for_persistence = ServiceRequestCreateRequest(
                **validated_payload.model_dump(
                    exclude={"canonical_category_key", "selected_service_category"}
                ),
                canonical_category_key=category.canonical_key,
                selected_service_category=category.display_name,
            )

        try:
            persisted_request = await self._requests.create_service_request(
                customer.id,
                payload_for_persistence,
                status="open",
                ml_classification=ml_snapshot,
            )
        except RepositoryError as exc:
            logger.error("Failed to persist service request (%s).", type(exc).__name__)
            raise RequestPersistenceError("Failed to persist validated service request.") from exc
        except ValueError as exc:
            raise RequestValidationError("Service request failed domain validation.") from exc

        return ServiceRequestIntakeResult(
            persisted=True,
            status="open",
            workflow_type="customer_to_provider",
            recommended_workflow="customer_to_provider",
            requires_clarification=False,
            matching_allowed=True,
            canonical_category_key=persisted_request.canonical_category_key,
            selected_service_category=persisted_request.selected_service_category,
            secondary_categories=[],
            clarification_reason=None,
            ml_classification=persisted_request.ml_classification,
            service_request=persisted_request,
        )
