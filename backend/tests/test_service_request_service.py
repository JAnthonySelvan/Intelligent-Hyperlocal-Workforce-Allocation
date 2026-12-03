"""Isolated unit tests for Task 10.1 ``ServiceRequestService``.

Uses mocked repository dependencies and ``httpx.MockTransport`` / async client mocks
without touching MongoDB, running the ML server, or modifying schemas/repositories.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest
from bson import ObjectId

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import backend.app.services as services_pkg
from backend.app.core.config import Settings
from backend.app.repositories.base import DatabaseOperationError, InvalidIdentifierError
from backend.app.schemas.service_category import ServiceCategoryResponse
from backend.app.schemas.service_request import (
    ServiceRequestAddress,
    ServiceRequestCreateRequest,
    ServiceRequestMLClassification,
    ServiceRequestResponse,
)
from backend.app.schemas.user import UserResponse
from backend.app.schemas.worker_common import GeoJsonPoint
from backend.app.services.service_request_service import (
    MODEL1_TO_C2P_CATEGORY_KEY,
    CategoryMappingError,
    CustomerAuthorizationError,
    InvalidMLResponseError,
    MLServiceUnavailableError,
    RequestPersistenceError,
    RequestValidationError,
    ServiceRequestIntakeResult,
    ServiceRequestService,
)


def _sample_settings() -> Settings:
    return Settings(
        app_env="development",
        ml_service_base_url="http://ml-service.test:8000/",
        mongodb_database="hyperlocal_workforce",
    )


def _sample_customer(
    *,
    role: str = "customer",
    account_status: str = "active",
    deleted_at: datetime | None = None,
) -> UserResponse:
    now = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
    return UserResponse(
        id=str(ObjectId("67502a000000000000000101")),
        role=role,  # type: ignore[arg-type]
        full_name="Ananya Krishnan",
        email="ananya.customer@demo.hyperlocal.invalid",
        phone="+919800001001",
        email_verified=True,
        phone_verified=True,
        account_status=account_status,  # type: ignore[arg-type]
        default_location=None,
        profile_completed=True,
        last_login_at=None,
        deleted_at=deleted_at,
        created_at=now,
        updated_at=now,
    )


def _sample_category(
    canonical_key: str,
    *,
    display_name: str,
    model1_label: str | None,
    worker_type: str = "service_provider",
    supported_workflows: list[str] | None = None,
    is_active: bool = True,
) -> ServiceCategoryResponse:
    now = datetime(2026, 12, 3, 0, 0, tzinfo=UTC)
    return ServiceCategoryResponse(
        id=str(ObjectId()),
        canonical_key=canonical_key,
        display_name=display_name,  # type: ignore[arg-type]
        worker_type=worker_type,  # type: ignore[arg-type]
        description=f"Catalog entry for {display_name} home services.",
        supported_workflows=supported_workflows or ["customer_to_provider"],  # type: ignore[arg-type]
        model1_label=model1_label,  # type: ignore[arg-type]
        model3_task_skill=None,
        model4_category=display_name,  # type: ignore[arg-type]
        model4_supported_workflows=["customer_to_provider"],
        esco_reference=None,
        is_active=is_active,
        created_at=now,
        updated_at=now,
    )


def _sample_request_payload(
    *,
    workflow_type: str = "customer_to_provider",
    request_text: str | None = "Main MCB keeps tripping in kitchen",
    canonical_category_key: str | None = None,
    selected_service_category: str | None = None,
) -> ServiceRequestCreateRequest:
    start = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)
    return ServiceRequestCreateRequest(
        workflow_type=workflow_type,  # type: ignore[arg-type]
        request_text=request_text,
        canonical_category_key=canonical_category_key,
        selected_service_category=selected_service_category,
        task_complexity="Medium",
        expected_duration_hours=2.0,
        number_of_workers=1,
        urgency="Urgent",
        material_required=True,
        location=GeoJsonPoint(coordinates=(80.2496, 13.0102)),
        address=ServiceRequestAddress(
            city="Chennai",
            locality="Guindy",
            postal_code="600032",
            street_line="14 Demo Cross Street",
            location_zone="Urban",
        ),
        scheduled_start=start,
        scheduled_end=start + timedelta(hours=2),
    )


def _mock_repositories(
    *,
    customer: UserResponse | None = None,
    category: ServiceCategoryResponse | None = None,
) -> tuple[AsyncMock, AsyncMock, AsyncMock]:
    user_repo = AsyncMock()
    user_repo.find_by_id = AsyncMock(return_value=customer)

    category_repo = AsyncMock()
    category_repo.find_by_canonical_key = AsyncMock(return_value=category)

    request_repo = AsyncMock()

    async def _create_service_request(
        requester_id: str | ObjectId,
        payload: ServiceRequestCreateRequest,
        *,
        status: str = "draft",
        ml_classification: ServiceRequestMLClassification | None = None,
    ) -> ServiceRequestResponse:
        now = datetime(2026, 12, 4, 0, 0, tzinfo=UTC)
        scheduled_end = payload.scheduled_end or (
            payload.scheduled_start + timedelta(hours=payload.expected_duration_hours)
        )
        return ServiceRequestResponse(
            id=str(ObjectId("67502e000000000000000999")),
            requester_id=str(requester_id),
            workflow_type=payload.workflow_type,
            request_text=payload.request_text,
            ml_classification=ml_classification,
            canonical_category_key=payload.canonical_category_key,
            selected_service_category=payload.selected_service_category,
            task_complexity=payload.task_complexity,
            expected_duration_hours=payload.expected_duration_hours,
            number_of_workers=payload.number_of_workers,
            urgency=payload.urgency,
            material_required=payload.material_required,
            location=payload.location,
            address=payload.address,
            scheduled_start=payload.scheduled_start,
            scheduled_end=scheduled_end,
            status=status,  # type: ignore[arg-type]
            price_range_estimate=None,
            selected_booking_id=None,
            linked_helper_requirement_id=None,
            is_deleted=False,
            created_at=now,
            updated_at=now,
        )

    request_repo.create_service_request = AsyncMock(side_effect=_create_service_request)
    return user_repo, category_repo, request_repo


def _mock_http_client(handler: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _ml_json(
    *,
    predicted_category: str = "Electrician",
    status: str = "classified",
    needs_clarification: bool = False,
    confidence: float = 0.94,
    probabilities: dict[str, float] | None = None,
    secondary_categories: list[str] | None = None,
    clarification_reason: str | None = None,
    model_version: str = "1.0.0",
    success: bool = True,
) -> dict[str, Any]:
    return {
        "success": success,
        "predicted_category": predicted_category,
        "confidence": confidence,
        "probabilities": probabilities or {predicted_category: confidence},
        "status": status,
        "needs_clarification": needs_clarification,
        "secondary_categories": secondary_categories or [],
        "clarification_reason": clarification_reason,
        "model_version": model_version,
    }


@pytest.mark.parametrize(
    ("model1_label", "expected_key", "expected_display"),
    [
        ("Electrician", "electrician", "Electrician"),
        ("Plumber", "plumber", "Plumber"),
        ("Carpenter", "carpenter", "Carpenter"),
        ("Painter", "painter", "Painter"),
        ("AC Technician", "ac_technician", "AC Technician"),
    ],
)
def test_successful_classification_and_request_creation(
    model1_label: str,
    expected_key: str,
    expected_display: str,
) -> None:
    customer = _sample_customer()
    category = _sample_category(
        expected_key,
        display_name=expected_display,
        model1_label=model1_label,
    )
    user_repo, category_repo, request_repo = _mock_repositories(
        customer=customer,
        category=category,
    )
    captured_requests: list[tuple[str, str, dict[str, Any]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append((request.method, str(request.url), json.loads(request.content)))
        return httpx.Response(
            200,
            json=_ml_json(predicted_category=model1_label, status="classified"),
        )

    async def _run() -> ServiceRequestIntakeResult:
        async with _mock_http_client(handler) as ml_client:
            service = ServiceRequestService(
                user_repository=user_repo,
                service_category_repository=category_repo,
                service_request_repository=request_repo,
                settings=_sample_settings(),
                ml_http_client=ml_client,
            )
            return await service.create_customer_to_provider_request(
                customer_id=customer.id,
                payload=_sample_request_payload(request_text=f"Need {model1_label} repair at home"),
            )

    result = asyncio.run(_run())

    assert len(captured_requests) == 1
    method, url, body = captured_requests[0]
    assert method == "POST"
    assert url == "http://ml-service.test:8000/api/ml/classify"
    assert body == {"request_text": f"Need {model1_label} repair at home"}

    category_repo.find_by_canonical_key.assert_awaited_once_with(expected_key, active_only=True)
    request_repo.create_service_request.assert_awaited_once()
    assert isinstance(result, ServiceRequestIntakeResult)
    assert result.persisted is True
    assert result.status == "open"
    assert result.matching_allowed is True
    assert result.requires_clarification is False
    assert result.recommended_workflow == "customer_to_provider"
    assert result.canonical_category_key == expected_key
    assert result.selected_service_category == expected_display
    assert result.ml_classification is not None
    assert result.ml_classification.predicted_category == model1_label
    assert result.service_request is not None
    assert result.service_request.requester_id == customer.id
    assert result.service_request.status == "open"
    assert result.service_request.canonical_category_key == expected_key
    assert result.service_request.selected_service_category == expected_display


def test_cleaning_taxonomy_mapping_from_model1_cleaning() -> None:
    customer = _sample_customer()
    cleaning_category = _sample_category(
        "cleaning_service",
        display_name="Cleaning Service",
        model1_label="Cleaning",
    )
    user_repo, category_repo, request_repo = _mock_repositories(
        customer=customer,
        category=cleaning_category,
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_ml_json(
                predicted_category="Cleaning",
                probabilities={"Cleaning": 0.91, "Helper": 0.05},
            ),
        )

    async def _run() -> ServiceRequestIntakeResult:
        async with _mock_http_client(handler) as ml_client:
            service = ServiceRequestService(
                user_repository=user_repo,
                service_category_repository=category_repo,
                service_request_repository=request_repo,
                settings=_sample_settings(),
                ml_http_client=ml_client,
            )
            return await service.create_customer_to_provider_request(
                customer_id=customer.id,
                payload=_sample_request_payload(
                    request_text="Bathroom tiles have stains and need deep scrubbing"
                ),
            )

    result = asyncio.run(_run())

    assert MODEL1_TO_C2P_CATEGORY_KEY["Cleaning"] == "cleaning_service"
    category_repo.find_by_canonical_key.assert_awaited_once_with(
        "cleaning_service", active_only=True
    )
    request_repo.create_service_request.assert_awaited_once()
    assert result.persisted is True
    assert result.canonical_category_key == "cleaning_service"
    assert result.selected_service_category == "Cleaning Service"
    assert result.ml_classification is not None
    assert result.ml_classification.predicted_category == "Cleaning"
    assert result.service_request is not None
    assert result.service_request.canonical_category_key == "cleaning_service"
    assert result.service_request.selected_service_category == "Cleaning Service"


@pytest.mark.parametrize(
    ("status_value", "needs_clarification_flag", "predicted", "secondary", "reason"),
    [
        (
            "ambiguous",
            True,
            "Electrician",
            ["Plumber"],
            "Low classification confidence or narrow margin; please clarify.",
        ),
        (
            "ambiguous",
            False,  # Even inconsistent boolean flag on ambiguous status must still halt cleanly
            "Electrician",
            ["AC Technician"],
            "Please clarify whether AC cooling or house wiring is affected.",
        ),
        (
            "potential_multi_service",
            True,
            "Electrician",
            ["Plumber"],
            "Request may involve multiple services (Electrician, Plumber).",
        ),
    ],
)
def test_ambiguous_and_multi_service_classifications_write_nothing(
    status_value: str,
    needs_clarification_flag: bool,
    predicted: str,
    secondary: list[str],
    reason: str,
) -> None:
    customer = _sample_customer()
    user_repo, category_repo, request_repo = _mock_repositories(customer=customer)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_ml_json(
                predicted_category=predicted,
                confidence=0.44,
                probabilities={predicted: 0.44, secondary[0]: 0.39},
                status=status_value,
                needs_clarification=needs_clarification_flag,
                secondary_categories=secondary,
                clarification_reason=reason,
            ),
        )

    async def _run() -> ServiceRequestIntakeResult:
        async with _mock_http_client(handler) as ml_client:
            service = ServiceRequestService(
                user_repository=user_repo,
                service_category_repository=category_repo,
                service_request_repository=request_repo,
                settings=_sample_settings(),
                ml_http_client=ml_client,
            )
            return await service.create_customer_to_provider_request(
                customer_id=customer.id,
                payload=_sample_request_payload(request_text="Fix kitchen tap and fan switch"),
            )

    result = asyncio.run(_run())

    assert result.persisted is False
    assert result.status == "needs_clarification"
    assert result.requires_clarification is True
    assert result.matching_allowed is False
    assert result.recommended_workflow is None
    assert result.canonical_category_key is None
    assert result.selected_service_category is None
    assert result.secondary_categories == secondary
    assert result.clarification_reason == reason
    assert result.ml_classification is not None
    assert result.service_request is None
    category_repo.find_by_canonical_key.assert_not_awaited()
    request_repo.create_service_request.assert_not_awaited()


def test_out_of_scope_classification_halts_without_db_write() -> None:
    customer = _sample_customer()
    user_repo, category_repo, request_repo = _mock_repositories(customer=customer)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_ml_json(
                predicted_category="Out-of-Scope",
                confidence=0.19,
                probabilities={"Electrician": 0.19, "Plumber": 0.17},
                status="out_of_scope",
                needs_clarification=True,
                clarification_reason="Outside the 7 supported home-service categories.",
            ),
        )

    async def _run() -> ServiceRequestIntakeResult:
        async with _mock_http_client(handler) as ml_client:
            service = ServiceRequestService(
                user_repository=user_repo,
                service_category_repository=category_repo,
                service_request_repository=request_repo,
                settings=_sample_settings(),
                ml_http_client=ml_client,
            )
            return await service.create_customer_to_provider_request(
                customer_id=customer.id,
                payload=_sample_request_payload(request_text="I want to order biryani"),
            )

    result = asyncio.run(_run())

    assert result.persisted is False
    assert result.status == "out_of_scope"
    assert result.requires_clarification is True
    assert result.matching_allowed is False
    assert result.canonical_category_key is None
    assert result.selected_service_category is None
    assert result.ml_classification is not None
    assert result.ml_classification.predicted_category == "Out-of-Scope"
    assert result.service_request is None
    category_repo.find_by_canonical_key.assert_not_awaited()
    request_repo.create_service_request.assert_not_awaited()


def test_generic_helper_requires_clarification_and_never_maps_to_provider_category() -> None:
    customer = _sample_customer()
    user_repo, category_repo, request_repo = _mock_repositories(customer=customer)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_ml_json(
                predicted_category="Helper",
                confidence=0.92,
                probabilities={"Helper": 0.92, "Cleaning": 0.05},
                status="classified",
                needs_clarification=False,
            ),
        )

    async def _run() -> ServiceRequestIntakeResult:
        async with _mock_http_client(handler) as ml_client:
            service = ServiceRequestService(
                user_repository=user_repo,
                service_category_repository=category_repo,
                service_request_repository=request_repo,
                settings=_sample_settings(),
                ml_http_client=ml_client,
            )
            return await service.create_customer_to_provider_request(
                customer_id=customer.id,
                payload=_sample_request_payload(
                    request_text="Need two people to carry heavy wardrobe upstairs"
                ),
            )

    result = asyncio.run(_run())

    assert "Helper" not in MODEL1_TO_C2P_CATEGORY_KEY
    assert result.persisted is False
    assert result.status == "needs_clarification"
    assert result.requires_clarification is True
    assert result.matching_allowed is False
    assert result.recommended_workflow == "customer_to_helper"
    assert result.canonical_category_key is None
    assert result.selected_service_category is None
    assert result.ml_classification is not None
    assert result.ml_classification.predicted_category == "Helper"
    assert result.service_request is None
    category_repo.find_by_canonical_key.assert_not_awaited()
    request_repo.create_service_request.assert_not_awaited()


@pytest.mark.parametrize(
    "transport_error",
    [
        httpx.ReadTimeout("Timed out reading Model 1 response"),
        httpx.ConnectTimeout("Timed out connecting to Model 1"),
        httpx.ConnectError("Connection refused"),
    ],
)
def test_ml_timeout_and_connection_errors_raise_unavailable_without_db_write(
    transport_error: Exception,
) -> None:
    customer = _sample_customer()
    user_repo, category_repo, request_repo = _mock_repositories(customer=customer)

    def handler(request: httpx.Request) -> httpx.Response:
        raise type(transport_error)(str(transport_error), request=request)  # type: ignore[call-arg]

    async def _run() -> None:
        async with _mock_http_client(handler) as ml_client:
            service = ServiceRequestService(
                user_repository=user_repo,
                service_category_repository=category_repo,
                service_request_repository=request_repo,
                settings=_sample_settings(),
                ml_http_client=ml_client,
            )
            await service.create_customer_to_provider_request(
                customer_id=customer.id,
                payload=_sample_request_payload(),
            )

    with pytest.raises(MLServiceUnavailableError):
        asyncio.run(_run())

    request_repo.create_service_request.assert_not_awaited()


@pytest.mark.parametrize("status_code", [503, 500, 422, 404])
def test_ml_non_200_responses_raise_unavailable_without_db_write(status_code: int) -> None:
    customer = _sample_customer()
    user_repo, category_repo, request_repo = _mock_repositories(customer=customer)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"detail": "error"})

    async def _run() -> None:
        async with _mock_http_client(handler) as ml_client:
            service = ServiceRequestService(
                user_repository=user_repo,
                service_category_repository=category_repo,
                service_request_repository=request_repo,
                settings=_sample_settings(),
                ml_http_client=ml_client,
            )
            await service.create_customer_to_provider_request(
                customer_id=customer.id,
                payload=_sample_request_payload(),
            )

    with pytest.raises(MLServiceUnavailableError) as exc_info:
        asyncio.run(_run())
    assert str(status_code) in str(exc_info.value)
    request_repo.create_service_request.assert_not_awaited()


@pytest.mark.parametrize(
    "bad_response_kwargs",
    [
        {"content": b"not-json"},
        {"json": ["unexpected", "list"]},
        {"json": _ml_json(success=False)},
        {"json": {**_ml_json(), "success": "true"}},  # non-bool flag rejected
        {"json": {**_ml_json(), "predicted_category": "Cleaning Service"}},  # invalid M1 label
        {"json": {**_ml_json(), "predicted_category": "UnknownTrade"}},
        {"json": {**_ml_json(), "confidence": 1.75}},
        {"json": {**_ml_json(), "confidence": True}},
        {"json": {**_ml_json(), "probabilities": {}}},
        {"json": {**_ml_json(), "status": "completed"}},
        {"json": {**_ml_json(), "model_version": "   "}},
    ],
)
def test_invalid_ml_responses_raise_invalid_ml_response_error(
    bad_response_kwargs: dict[str, Any],
) -> None:
    customer = _sample_customer()
    user_repo, category_repo, request_repo = _mock_repositories(customer=customer)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, **bad_response_kwargs)

    async def _run() -> None:
        async with _mock_http_client(handler) as ml_client:
            service = ServiceRequestService(
                user_repository=user_repo,
                service_category_repository=category_repo,
                service_request_repository=request_repo,
                settings=_sample_settings(),
                ml_http_client=ml_client,
            )
            await service.create_customer_to_provider_request(
                customer_id=customer.id,
                payload=_sample_request_payload(),
            )

    with pytest.raises(InvalidMLResponseError):
        asyncio.run(_run())

    request_repo.create_service_request.assert_not_awaited()


def test_category_mapping_errors_when_catalog_missing_or_mismatched() -> None:
    customer = _sample_customer()

    # Case 1: active category missing in catalog
    user_repo, cat_repo_missing, request_repo = _mock_repositories(
        customer=customer,
        category=None,
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_ml_json(predicted_category="Electrician"))

    async def _run(cat_repo: AsyncMock) -> None:
        async with _mock_http_client(handler) as ml_client:
            service = ServiceRequestService(
                user_repository=user_repo,
                service_category_repository=cat_repo,
                service_request_repository=request_repo,
                settings=_sample_settings(),
                ml_http_client=ml_client,
            )
            await service.create_customer_to_provider_request(
                customer_id=customer.id,
                payload=_sample_request_payload(),
            )

    with pytest.raises(CategoryMappingError):
        asyncio.run(_run(cat_repo_missing))

    # Case 2: inactive electrician category in catalog
    inactive_cat = _sample_category(
        "electrician",
        display_name="Electrician",
        model1_label="Electrician",
        is_active=False,
    )
    _, cat_repo_inactive, _ = _mock_repositories(customer=customer, category=inactive_cat)
    with pytest.raises(CategoryMappingError):
        asyncio.run(_run(cat_repo_inactive))

    # Case 3: wrong catalog record returned (mismatched display_name / model1_label)
    mismatched_cat = _sample_category(
        "plumber",
        display_name="Plumber",
        model1_label="Plumber",
    )
    _, cat_repo_mismatch, _ = _mock_repositories(customer=customer, category=mismatched_cat)
    with pytest.raises(CategoryMappingError):
        asyncio.run(_run(cat_repo_mismatch))

    request_repo.create_service_request.assert_not_awaited()


def test_customer_authorization_and_request_validation_guards() -> None:
    ml_client = AsyncMock()
    category_repo = AsyncMock()
    request_repo = AsyncMock()

    # 1. Missing customer user
    user_repo_missing = AsyncMock()
    user_repo_missing.find_by_id = AsyncMock(return_value=None)
    service_missing = ServiceRequestService(
        user_repository=user_repo_missing,
        service_category_repository=category_repo,
        service_request_repository=request_repo,
        settings=_sample_settings(),
        ml_http_client=ml_client,
    )
    with pytest.raises(CustomerAuthorizationError):
        asyncio.run(
            service_missing.create_customer_to_provider_request(
                customer_id=str(ObjectId()),
                payload=_sample_request_payload(),
            )
        )

    # 2. Invalid customer ObjectId
    user_repo_bad_id = AsyncMock()
    user_repo_bad_id.find_by_id = AsyncMock(
        side_effect=InvalidIdentifierError("Invalid id", field_name="user_id")
    )
    service_bad_id = ServiceRequestService(
        user_repository=user_repo_bad_id,
        service_category_repository=category_repo,
        service_request_repository=request_repo,
        settings=_sample_settings(),
        ml_http_client=ml_client,
    )
    with pytest.raises(CustomerAuthorizationError):
        asyncio.run(
            service_bad_id.create_customer_to_provider_request(
                customer_id="not-an-objectid",
                payload=_sample_request_payload(),
            )
        )

    # 3. Non-customer role (provider) & suspended customer
    for bad_user in (
        _sample_customer(role="provider"),
        _sample_customer(account_status="suspended"),
    ):
        ur = AsyncMock()
        ur.find_by_id = AsyncMock(return_value=bad_user)
        svc = ServiceRequestService(
            user_repository=ur,
            service_category_repository=category_repo,
            service_request_repository=request_repo,
            settings=_sample_settings(),
            ml_http_client=ml_client,
        )
        with pytest.raises(CustomerAuthorizationError):
            asyncio.run(
                svc.create_customer_to_provider_request(
                    customer_id=bad_user.id,
                    payload=_sample_request_payload(),
                )
            )

    # 4. Wrong workflow rejected before customer/ML calls
    with pytest.raises(RequestValidationError):
        asyncio.run(
            service_missing.create_customer_to_provider_request(
                customer_id=str(ObjectId()),
                payload=_sample_request_payload(
                    workflow_type="customer_to_helper",
                    request_text=None,
                    selected_service_category="Furniture Moving",
                ),
            )
        )

    ml_client.post.assert_not_awaited()
    request_repo.create_service_request.assert_not_awaited()


def test_direct_confirmed_category_skips_model1_and_handles_repo_errors() -> None:
    customer = _sample_customer()
    elec_cat = _sample_category(
        "electrician",
        display_name="Electrician",
        model1_label="Electrician",
    )
    user_repo, category_repo, request_repo = _mock_repositories(
        customer=customer,
        category=elec_cat,
    )
    ml_client = AsyncMock()

    service = ServiceRequestService(
        user_repository=user_repo,
        service_category_repository=category_repo,
        service_request_repository=request_repo,
        settings=_sample_settings(),
        ml_http_client=ml_client,
    )
    direct_result = asyncio.run(
        service.create_customer_to_provider_request(
            customer_id=customer.id,
            payload=_sample_request_payload(
                request_text="Fix my room",
                canonical_category_key="electrician",
            ),
        )
    )
    assert direct_result.persisted is True
    assert direct_result.canonical_category_key == "electrician"
    assert direct_result.selected_service_category == "Electrician"
    assert direct_result.ml_classification is None
    ml_client.post.assert_not_awaited()

    # Repository failure translates safely to RequestPersistenceError
    request_repo.create_service_request = AsyncMock(
        side_effect=DatabaseOperationError(
            "write failed",
            collection_name="service_requests",
            operation="insert_one",
        )
    )
    with pytest.raises(RequestPersistenceError):
        asyncio.run(
            service.create_customer_to_provider_request(
                customer_id=customer.id,
                payload=_sample_request_payload(canonical_category_key="electrician"),
            )
        )

    assert "ServiceRequestService" in services_pkg.__all__
