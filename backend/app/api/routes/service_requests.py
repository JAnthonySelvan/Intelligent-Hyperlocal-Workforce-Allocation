"""FastAPI HTTP route for customer service request classification and creation."""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from ...core.config import Settings, get_cached_settings
from ...db.connection import get_database
from ...repositories.base import RepositoryError
from ...repositories.service_category_repository import ServiceCategoryRepository
from ...repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ...repositories.service_request_repository import ServiceRequestRepository
from ...repositories.user_repository import UserRepository
from ...schemas.service_request import ServiceRequestCreateRequest
from ...services.provider_discovery_service import (
    DiscoveryAuthorizationError,
    DiscoveryDatabaseError,
    InvalidDiscoveryRequestError,
    ProviderDiscoveryResult,
    ProviderDiscoveryService,
    ProviderDiscoveryServiceError,
    RequestNotEligibleForDiscoveryError,
    ServiceRequestNotFoundError,
)
from ...services.service_request_service import (
    CategoryMappingError,
    CustomerAuthorizationError,
    InvalidMLResponseError,
    MLServiceUnavailableError,
    RequestPersistenceError,
    RequestValidationError,
    ServiceRequestIntakeResult,
    ServiceRequestService,
    ServiceRequestServiceError,
)

logger = logging.getLogger(__name__)

# TEMPORARY DEVELOPMENT-ONLY DEMO IDENTITY:
# Seeded development customer email created by backend/scripts/seed_dev_db.py.
# Must be replaced by verified JWT session dependency before production auth rollout.
TEMPORARY_DEMO_CUSTOMER_EMAIL = "ananya.customer@demo.hyperlocal.invalid"
_FORBIDDEN_IDENTITY_QUERY_PARAMS: tuple[str, ...] = ("customer_id", "requester_id", "user_id")

router = APIRouter(prefix="/service-requests", tags=["Service Requests"])


def get_ml_http_client() -> Any | None:
    """Return an optional injected async HTTP client (overridable in tests)."""
    return None


async def get_temporary_demo_customer_id(
    request: Request,
    settings: Annotated[Settings, Depends(get_cached_settings)],
) -> str:
    """TEMPORARY dev-only customer identity resolver from MongoDB.

    NOT production authentication. Disabled outside ``app_env == "development"`` and
    never trusts client-supplied customer identifiers from body, query, or headers.
    Replace with JWT bearer token authentication when auth endpoints are implemented.
    """
    if settings.app_env != "development":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Temporary development demo authentication is disabled outside "
                "the development environment."
            ),
        )

    for forbidden_param in _FORBIDDEN_IDENTITY_QUERY_PARAMS:
        if forbidden_param in request.query_params:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Client-supplied '{forbidden_param}' query parameter is not permitted.",
            )

    database = get_database(request)
    user_repo = UserRepository(database)
    try:
        demo_user = await user_repo.find_by_email(
            TEMPORARY_DEMO_CUSTOMER_EMAIL,
            include_deleted=False,
        )
    except RepositoryError as exc:
        logger.error("Failed to resolve demo customer from MongoDB (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to resolve authenticated demo customer account.",
        ) from exc

    if demo_user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Seeded development demo customer account was not found.",
        )
    if (
        demo_user.role != "customer"
        or demo_user.account_status != "active"
        or demo_user.deleted_at is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Resolved demo account is not authorized as an active customer.",
        )
    return demo_user.id


def get_service_request_service(
    database: Annotated[Any, Depends(get_database)],
    settings: Annotated[Settings, Depends(get_cached_settings)],
    ml_http_client: Annotated[Any | None, Depends(get_ml_http_client)],
) -> ServiceRequestService:
    """Construct ``ServiceRequestService`` using request-scoped database repositories."""
    return ServiceRequestService(
        user_repository=UserRepository(database),
        service_category_repository=ServiceCategoryRepository(database),
        service_request_repository=ServiceRequestRepository(database),
        settings=settings,
        ml_http_client=ml_http_client,
    )


def get_provider_discovery_service(
    database: Annotated[Any, Depends(get_database)],
) -> ProviderDiscoveryService:
    """Construct ``ProviderDiscoveryService`` using request-scoped database repositories."""
    return ProviderDiscoveryService(
        user_repository=UserRepository(database),
        service_category_repository=ServiceCategoryRepository(database),
        service_request_repository=ServiceRequestRepository(database),
        service_provider_profile_repository=ServiceProviderProfileRepository(database),
    )


def _map_customer_auth_error(exc: Exception) -> HTTPException:
    message = str(exc)
    lowered = message.lower()
    if "not found" in lowered or "required" in lowered or "invalid" in lowered:
        return HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=message,
        )
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=message,
    )


@router.post(
    "",
    response_model=ServiceRequestIntakeResult,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_201_CREATED: {"model": ServiceRequestIntakeResult},
    },
    summary="Classify and create a customer service request",
)
async def create_service_request(
    payload: ServiceRequestCreateRequest,
    response: Response,
    customer_id: Annotated[str, Depends(get_temporary_demo_customer_id)],
    service: Annotated[ServiceRequestService, Depends(get_service_request_service)],
) -> ServiceRequestIntakeResult:
    """Delegate customer request intake to ``ServiceRequestService``."""
    try:
        result = await service.create_customer_to_provider_request(
            customer_id=customer_id,
            payload=payload,
        )
    except RequestValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except CustomerAuthorizationError as exc:
        raise _map_customer_auth_error(exc) from exc
    except MLServiceUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service classification service is currently unavailable.",
        ) from exc
    except InvalidMLResponseError as exc:
        logger.error("Invalid Model 1 response encountered during request intake.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Service classification returned an invalid response.",
        ) from exc
    except (CategoryMappingError, RequestPersistenceError, ServiceRequestServiceError) as exc:
        logger.error("Internal service error during request intake (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process service request due to an internal error.",
        ) from exc

    response.status_code = (
        status.HTTP_201_CREATED if result.persisted else status.HTTP_200_OK
    )
    return result


@router.get(
    "/{request_id}/providers",
    response_model=ProviderDiscoveryResult,
    status_code=status.HTTP_200_OK,
    summary="Discover eligible nearby service providers for a service request",
)
async def list_matching_providers_for_request(
    request_id: str,
    customer_id: Annotated[str, Depends(get_temporary_demo_customer_id)],
    discovery_service: Annotated[
        ProviderDiscoveryService, Depends(get_provider_discovery_service)
    ],
    max_distance_km: Annotated[float, Query(gt=0.0, le=100.0)] = 25.0,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ProviderDiscoveryResult:
    """Retrieve privacy-safe matching providers using MongoDB geo and eligibility filters."""
    try:
        return await discovery_service.discover_providers_for_request(
            request_id=request_id,
            customer_id=customer_id,
            max_distance_km=max_distance_km,
            limit=limit,
        )
    except InvalidDiscoveryRequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except ServiceRequestNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except DiscoveryAuthorizationError as exc:
        raise _map_customer_auth_error(exc) from exc
    except RequestNotEligibleForDiscoveryError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except (DiscoveryDatabaseError, ProviderDiscoveryServiceError) as exc:
        logger.error("Internal error during provider discovery (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve matching providers due to an internal error.",
        ) from exc
