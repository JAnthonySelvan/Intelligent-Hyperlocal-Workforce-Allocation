"""Focused unit tests for MVP ServiceRequest and Booking Pydantic v2 schemas."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from bson import ObjectId
from pydantic import ValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.schemas.booking import (
    Booking,
    BookingCreateRequest,
    BookingResponse,
    BookingStatusUpdateRequest,
)
from backend.app.schemas.service_request import (
    ServiceRequest,
    ServiceRequestAddress,
    ServiceRequestCreateRequest,
    ServiceRequestMLClassification,
    ServiceRequestPriceRangeEstimate,
    ServiceRequestResponse,
    ServiceRequestUpdateRequest,
)
from backend.app.schemas.worker_common import GeoJsonPoint


def _sample_address() -> ServiceRequestAddress:
    return ServiceRequestAddress(
        city="Chennai",
        locality="Guindy",
        postal_code="600032",
        street_line="14 Sample Cross Street",
        location_zone="Urban",
    )


def _sample_times() -> tuple[datetime, datetime, datetime]:
    now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
    start = now + timedelta(days=1)
    end = start + timedelta(hours=3)
    return now, start, end


def _valid_booking_doc(
    *,
    workflow_type: str = "customer_to_provider",
    status: str = "completed",
    service_request_id: ObjectId | None = None,
    helper_requirement_id: ObjectId | None = None,
    helper_application_id: ObjectId | None = None,
    parent_booking_id: ObjectId | None = None,
    requester_role: str = "customer",
    worker_role: str = "provider",
    canonical_category_key: str = "electrician",
    reviewed_by_requester: bool = True,
    address_unlocked: bool = True,
) -> dict[str, object]:
    now, start, end = _sample_times()
    cust_id = ObjectId("67501a000000000000000100")
    worker_id = ObjectId("67501a000000000000000101")
    prof_id = ObjectId("67501b000000000000000201")
    return {
        "_id": ObjectId("67501f000000000000000601"),
        "booking_code": "BK-20261203-0001",
        "workflow_type": workflow_type,
        "service_request_id": service_request_id,
        "helper_requirement_id": helper_requirement_id,
        "helper_application_id": helper_application_id,
        "parent_booking_id": parent_booking_id,
        "requester_id": cust_id,
        "requester_role": requester_role,
        "worker_id": worker_id,
        "worker_role": worker_role,
        "worker_profile_id": prof_id,
        "canonical_category_key": canonical_category_key,
        "scheduled_start": start,
        "scheduled_end": end,
        "expected_duration_hours": 3.0,
        "service_location": {
            "location": {"type": "Point", "coordinates": [80.2496, 13.0102]},
            "city": "Chennai",
            "locality": "Guindy",
            "location_zone": "Urban",
            "address_unlocked": address_unlocked,
        },
        "status": status,
        "status_history": [
            {
                "status": "pending_acceptance",
                "changed_by": cust_id,
                "reason": "Booking requested",
                "changed_at": now,
            }
        ],
        "requested_at": now,
        "completed_at": end if status == "completed" else None,
        "cancelled_at": end if status in {"cancelled_by_requester", "cancelled_by_worker"} else None,
        "reviewed_by_requester": reviewed_by_requester,
        "idempotency_key": "550e8400-e29b-41d4-a716-446655440000",
        "created_at": now,
        "updated_at": end,
    }


def test_service_request_accepts_customer_to_provider() -> None:
    _, start, end = _sample_times()
    req = ServiceRequestCreateRequest(
        workflow_type="customer_to_provider",
        request_text="  Main MCB keeps tripping in kitchen ",
        canonical_category_key="electrician",
        task_complexity="Medium",
        expected_duration_hours=2.0,
        number_of_workers=1,
        urgency="Urgent",
        material_required=True,
        location=GeoJsonPoint(coordinates=(80.2496, 13.0102)),
        address=_sample_address(),
        scheduled_start=start,
        scheduled_end=end,
    )
    assert req.workflow_type == "customer_to_provider"
    assert req.selected_service_category == "Electrician"


def test_service_request_accepts_customer_to_helper() -> None:
    _, start, _ = _sample_times()
    req = ServiceRequestCreateRequest(
        workflow_type="customer_to_helper",
        selected_service_category="Furniture Moving",
        task_complexity="Medium",
        expected_duration_hours=4.0,
        number_of_workers=2,
        urgency="Normal",
        material_required=False,
        location=GeoJsonPoint(coordinates=(80.2496, 13.0102)),
        address=_sample_address(),
        scheduled_start=start,
    )
    assert req.workflow_type == "customer_to_helper"
    assert req.canonical_category_key == "furniture_moving"


def test_service_request_rejects_provider_to_helper() -> None:
    now, start, end = _sample_times()
    with pytest.raises(ValidationError):
        ServiceRequestCreateRequest(
            workflow_type="provider_to_helper",  # type: ignore[arg-type]
            selected_service_category="Construction Assistance",
            task_complexity="Medium",
            expected_duration_hours=4.0,
            urgency="Normal",
            material_required=True,
            location=GeoJsonPoint(coordinates=(80.2496, 13.0102)),
            address=_sample_address(),
            scheduled_start=start,
        )

    with pytest.raises(ValidationError):
        ServiceRequestResponse.model_validate(
            {
                "_id": ObjectId(),
                "requester_id": ObjectId(),
                "workflow_type": "provider_to_helper",
                "canonical_category_key": "construction_assistance",
                "task_complexity": "Medium",
                "expected_duration_hours": 4.0,
                "number_of_workers": 2,
                "urgency": "Normal",
                "material_required": True,
                "location": {"type": "Point", "coordinates": [80.2496, 13.0102]},
                "address": _sample_address().model_dump(),
                "scheduled_start": start,
                "scheduled_end": end,
                "status": "open",
                "created_at": now,
                "updated_at": now,
            }
        )

    # provider_to_helper-only categories must also be rejected in ServiceRequestUpdateRequest
    with pytest.raises(ValidationError):
        ServiceRequestUpdateRequest(canonical_category_key="construction_assistance")


def test_workflows_reject_incompatible_canonical_categories() -> None:
    _, start, end = _sample_times()
    req_base = dict(
        task_complexity="Low",
        expected_duration_hours=2.0,
        urgency="Normal",
        material_required=False,
        location=GeoJsonPoint(coordinates=(80.25, 13.01)),
        address=_sample_address(),
        scheduled_start=start,
    )

    # customer_to_provider rejects helper skills and ambiguous/unsupported strings
    for bad in ("Furniture Moving", "General Labour", "Helper", "Out-of-Scope", "Carpentry Assistance"):
        with pytest.raises(ValidationError):
            ServiceRequestCreateRequest(
                workflow_type="customer_to_provider",
                selected_service_category=bad,
                **req_base,
            )

    # customer_to_helper rejects skilled trades and provider_to_helper-only categories
    for bad in ("Electrician", "Plumber", "Construction Assistance", "Painting Assistance", "Helper"):
        with pytest.raises(ValidationError):
            ServiceRequestCreateRequest(
                workflow_type="customer_to_helper",
                selected_service_category=bad,
                **req_base,
            )

    # provider_to_helper bookings reject skilled trades and customer_to_helper-only categories
    for bad_key in ("electrician", "furniture_moving", "gardening", "packing_assistance", "cleaning_service"):
        with pytest.raises(ValidationError):
            BookingCreateRequest(
                workflow_type="provider_to_helper",
                helper_requirement_id=str(ObjectId()),
                worker_id=str(ObjectId()),
                worker_profile_id=str(ObjectId()),
                canonical_category_key=bad_key,
                scheduled_start=start,
                scheduled_end=end,
                expected_duration_hours=3.0,
            )


def test_cleaning_service_vs_cleaning_assistance_distinction() -> None:
    _, start, _ = _sample_times()
    common = dict(
        task_complexity="Medium",
        expected_duration_hours=2.5,
        urgency="Normal",
        material_required=True,
        location=GeoJsonPoint(coordinates=(80.25, 13.01)),
        address=_sample_address(),
        scheduled_start=start,
    )

    c2p_clean = ServiceRequestCreateRequest(
        workflow_type="customer_to_provider",
        selected_service_category="Cleaning Service",
        **common,
    )
    assert c2p_clean.canonical_category_key == "cleaning_service"

    c2h_clean = ServiceRequestCreateRequest(
        workflow_type="customer_to_helper",
        selected_service_category="Cleaning Assistance",
        **common,
    )
    assert c2h_clean.canonical_category_key == "cleaning_assistance"

    # Cross-mapping or generic Model 1 "Cleaning" must fail
    with pytest.raises(ValidationError):
        ServiceRequestCreateRequest(
            workflow_type="customer_to_provider",
            selected_service_category="Cleaning Assistance",
            **common,
        )
    with pytest.raises(ValidationError):
        ServiceRequestCreateRequest(
            workflow_type="customer_to_provider",
            selected_service_category="Cleaning",
            **common,
        )
    with pytest.raises(ValidationError):
        ServiceRequestCreateRequest(
            workflow_type="customer_to_helper",
            selected_service_category="Cleaning Service",
            **common,
        )


def test_unresolved_ml_classifications_cannot_be_ready() -> None:
    now, start, end = _sample_times()
    base = {
        "_id": ObjectId(),
        "requester_id": ObjectId(),
        "workflow_type": "customer_to_provider",
        "request_text": "Need wiring and tap repair",
        "task_complexity": "Medium",
        "expected_duration_hours": 2.0,
        "number_of_workers": 1,
        "urgency": "Normal",
        "material_required": True,
        "location": {"type": "Point", "coordinates": [80.25, 13.01]},
        "address": _sample_address().model_dump(),
        "scheduled_start": start,
        "scheduled_end": end,
        "created_at": now,
        "updated_at": now,
    }

    ambiguous_ml = ServiceRequestMLClassification(
        predicted_category="Electrician",
        confidence=0.45,
        probabilities={"Electrician": 0.45, "Plumber": 0.40},
        status="ambiguous",
        needs_clarification=True,
        secondary_categories=["Plumber"],
        clarification_reason="Ambiguous request",
        model_version="1.0.0",
        classified_at=now,
    )
    held = ServiceRequest.model_validate(
        {**base, "ml_classification": ambiguous_ml, "status": "needs_clarification"}
    )
    assert held.status == "needs_clarification"

    for ready_status in ("open", "provider_selected", "booked"):
        with pytest.raises(ValidationError):
            ServiceRequestResponse.model_validate(
                {
                    **base,
                    "ml_classification": ambiguous_ml,
                    "canonical_category_key": "electrician",
                    "status": ready_status,
                }
            )

    # Generic "Helper" classification without confirmed canonical sub-skill cannot advance
    helper_ml = ServiceRequestMLClassification(
        predicted_category="Helper",
        confidence=0.91,
        probabilities={"Helper": 0.91},
        status="classified",
        needs_clarification=False,
        model_version="1.0.0",
        classified_at=now,
    )
    with pytest.raises(ValidationError):
        ServiceRequestResponse.model_validate(
            {
                **base,
                "workflow_type": "customer_to_helper",
                "ml_classification": helper_ml,
                "status": "open",
            }
        )

    # Out-of-Scope cannot enter open
    oos_ml = ServiceRequestMLClassification(
        predicted_category="Out-of-Scope",
        confidence=0.10,
        probabilities={"Electrician": 0.10},
        status="out_of_scope",
        needs_clarification=True,
        model_version="1.0.0",
        classified_at=now,
    )
    with pytest.raises(ValidationError):
        ServiceRequestResponse.model_validate(
            {
                **base,
                "ml_classification": oos_ml,
                "canonical_category_key": "electrician",
                "status": "open",
            }
        )


def test_booking_supports_all_three_workflows_with_correct_references() -> None:
    _, start, end = _sample_times()
    req_id = ObjectId()
    helper_req_id = ObjectId()
    app_id = ObjectId()
    parent_bk_id = ObjectId()
    worker_id = ObjectId()
    profile_id = ObjectId()

    b_c2p = BookingCreateRequest(
        workflow_type="customer_to_provider",
        service_request_id=req_id,
        worker_id=worker_id,
        worker_profile_id=profile_id,
        canonical_category_key="electrician",
        scheduled_start=start,
        scheduled_end=end,
        expected_duration_hours=3.0,
    )
    assert b_c2p.service_request_id == str(req_id)

    b_c2h = BookingCreateRequest(
        workflow_type="customer_to_helper",
        helper_requirement_id=helper_req_id,
        helper_application_id=app_id,
        worker_id=worker_id,
        worker_profile_id=profile_id,
        canonical_category_key="furniture_moving",
        scheduled_start=start,
        scheduled_end=end,
        expected_duration_hours=3.0,
    )
    assert b_c2h.helper_requirement_id == str(helper_req_id)

    b_p2h = BookingCreateRequest(
        workflow_type="provider_to_helper",
        helper_requirement_id=helper_req_id,
        parent_booking_id=parent_bk_id,
        worker_id=worker_id,
        worker_profile_id=profile_id,
        canonical_category_key="construction_assistance",
        scheduled_start=start,
        scheduled_end=end,
        expected_duration_hours=3.0,
    )
    assert b_p2h.parent_booking_id == str(parent_bk_id)

    # Response preserves provider_to_helper through helper_requirement_id + parent_booking_id
    p2h_resp = Booking.model_validate(
        _valid_booking_doc(
            workflow_type="provider_to_helper",
            helper_requirement_id=helper_req_id,
            parent_booking_id=parent_bk_id,
            requester_role="provider",
            worker_role="helper",
            canonical_category_key="construction_assistance",
        )
    )
    assert json.loads(p2h_resp.model_dump_json())["parent_booking_id"] == str(parent_bk_id)

    # Invalid reference combinations rejected
    with pytest.raises(ValidationError):
        BookingCreateRequest(
            workflow_type="customer_to_provider",
            worker_id=worker_id,
            worker_profile_id=profile_id,
            canonical_category_key="electrician",
            scheduled_start=start,
            scheduled_end=end,
            expected_duration_hours=3.0,
        )
    with pytest.raises(ValidationError):
        BookingCreateRequest(
            workflow_type="customer_to_helper",
            helper_requirement_id=helper_req_id,
            parent_booking_id=parent_bk_id,
            worker_id=worker_id,
            worker_profile_id=profile_id,
            canonical_category_key="furniture_moving",
            scheduled_start=start,
            scheduled_end=end,
            expected_duration_hours=3.0,
        )
    with pytest.raises(ValidationError):
        BookingCreateRequest(
            workflow_type="provider_to_helper",
            service_request_id=req_id,
            helper_requirement_id=helper_req_id,
            worker_id=worker_id,
            worker_profile_id=profile_id,
            canonical_category_key="loading_and_unloading",
            scheduled_start=start,
            scheduled_end=end,
            expected_duration_hours=3.0,
        )


def test_booking_client_payloads_cannot_set_requester_or_worker_role() -> None:
    _, start, end = _sample_times()
    base_create = dict(
        workflow_type="customer_to_provider",
        service_request_id=str(ObjectId()),
        worker_id=str(ObjectId()),
        worker_profile_id=str(ObjectId()),
        canonical_category_key="electrician",
        scheduled_start=start,
        scheduled_end=end,
        expected_duration_hours=2.0,
    )

    with pytest.raises(ValidationError):
        BookingCreateRequest(**base_create, requester_role="customer")  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        BookingCreateRequest(**base_create, worker_role="provider")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        BookingStatusUpdateRequest(status="accepted", requester_role="customer")  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        BookingStatusUpdateRequest(status="accepted", worker_role="provider")  # type: ignore[call-arg]

    # Preserved on BookingResponse
    resp = BookingResponse.model_validate(
        _valid_booking_doc(
            workflow_type="customer_to_provider",
            service_request_id=ObjectId(),
            requester_role="customer",
            worker_role="provider",
        )
    )
    assert resp.requester_role == "customer"
    assert resp.worker_role == "provider"


def test_booking_lifecycle_statuses_and_invariants() -> None:
    req_id = ObjectId()
    for status_name in (
        "pending_acceptance",
        "accepted",
        "in_progress",
        "completed",
        "rejected",
        "cancelled_by_requester",
        "cancelled_by_worker",
        "expired",
    ):
        resp = BookingResponse.model_validate(
            _valid_booking_doc(
                service_request_id=req_id,
                status=status_name,
                reviewed_by_requester=(status_name == "completed"),
                address_unlocked=(status_name in {"accepted", "in_progress", "completed"}),
            )
        )
        assert resp.status == status_name

    # Invalid update targets rejected
    with pytest.raises(ValidationError):
        BookingStatusUpdateRequest(status="pending_acceptance")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        BookingStatusUpdateRequest(status="archived")  # type: ignore[arg-type]

    # Missing required completion / cancellation timestamps or invalid invariants rejected
    doc = _valid_booking_doc(service_request_id=req_id, status="completed")
    with pytest.raises(ValidationError):
        BookingResponse.model_validate({**doc, "completed_at": None})
    with pytest.raises(ValidationError):
        BookingResponse.model_validate(
            {**doc, "status": "accepted", "completed_at": None, "reviewed_by_requester": True}
        )
    with pytest.raises(ValidationError):
        BookingResponse.model_validate(
            {
                **doc,
                "status": "pending_acceptance",
                "completed_at": None,
                "reviewed_by_requester": False,
                "service_location": {
                    "location": {"type": "Point", "coordinates": [80.25, 13.01]},
                    "city": "Chennai",
                    "location_zone": "Urban",
                    "address_unlocked": True,
                },
            }
        )
    with pytest.raises(ValidationError):
        BookingResponse.model_validate({**doc, "worker_id": doc["requester_id"]})


def test_booking_idempotency_key_scope_and_validation() -> None:
    _, start, end = _sample_times()
    valid_create = BookingCreateRequest(
        workflow_type="customer_to_provider",
        service_request_id=str(ObjectId()),
        worker_id=str(ObjectId()),
        worker_profile_id=str(ObjectId()),
        canonical_category_key="electrician",
        scheduled_start=start,
        scheduled_end=end,
        expected_duration_hours=2.0,
        idempotency_key="bk_req-2026:001",
    )
    assert valid_create.idempotency_key == "bk_req-2026:001"

    for bad_key in ("", "   ", "bad key spaces", "x" * 129):
        with pytest.raises(ValidationError):
            BookingCreateRequest(
                workflow_type="customer_to_provider",
                service_request_id=str(ObjectId()),
                worker_id=str(ObjectId()),
                worker_profile_id=str(ObjectId()),
                canonical_category_key="electrician",
                scheduled_start=start,
                scheduled_end=end,
                expected_duration_hours=2.0,
                idempotency_key=bad_key,
            )

    # BookingStatusUpdateRequest must NOT accept idempotency_key
    with pytest.raises(ValidationError):
        BookingStatusUpdateRequest(status="accepted", idempotency_key="valid-key")  # type: ignore[call-arg]


def test_system_managed_fields_empty_updates_geo_and_numeric_bounds() -> None:
    _, start, _ = _sample_times()

    with pytest.raises(ValidationError):
        ServiceRequestUpdateRequest()
    with pytest.raises(ValidationError):
        BookingStatusUpdateRequest()  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        ServiceRequestCreateRequest(
            workflow_type="customer_to_provider",
            selected_service_category="Electrician",
            task_complexity="Low",
            expected_duration_hours=1.5,
            urgency="Normal",
            material_required=False,
            location=GeoJsonPoint(coordinates=(80.25, 13.01)),
            address=_sample_address(),
            scheduled_start=start,
            status="booked",  # type: ignore[call-arg]
        )

    with pytest.raises(ValidationError):
        ServiceRequestUpdateRequest(requester_id=str(ObjectId()))  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        BookingStatusUpdateRequest(status="completed", reviewed_by_requester=True)  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        GeoJsonPoint(coordinates=(80.25, 95.0))

    with pytest.raises(ValidationError):
        ServiceRequestPriceRangeEstimate(
            min_inr=900.0,
            max_inr=700.0,
            model_version="1.0.0",
            calculated_at=start,
        )

    with pytest.raises(ValidationError):
        ServiceRequestCreateRequest(
            workflow_type="customer_to_provider",
            selected_service_category="Electrician",
            task_complexity="Low",
            expected_duration_hours=80.0,
            urgency="Normal",
            material_required=False,
            location=GeoJsonPoint(coordinates=(80.25, 13.01)),
            address=_sample_address(),
            scheduled_start=start,
        )


def test_response_workflow_references_and_cancellation_timestamps() -> None:
    now, start, end = _sample_times()
    sr_common = {
        "_id": ObjectId(),
        "requester_id": ObjectId(),
        "request_text": "Need electrical panel check",
        "task_complexity": "Low",
        "expected_duration_hours": 1.5,
        "number_of_workers": 1,
        "urgency": "Normal",
        "material_required": False,
        "location": {"type": "Point", "coordinates": [80.25, 13.01]},
        "address": _sample_address().model_dump(),
        "scheduled_start": start,
        "scheduled_end": end,
        "status": "ready_for_matching",
        "created_at": now,
        "updated_at": now,
    }

    # customer_to_provider cannot carry linked_helper_requirement_id
    with pytest.raises(ValidationError):
        ServiceRequestResponse.model_validate(
            {
                **sr_common,
                "workflow_type": "customer_to_provider",
                "selected_service_category": "Electrician",
                "canonical_category_key": "electrician",
                "linked_helper_requirement_id": ObjectId(),
            }
        )

    # customer_to_helper cannot carry selected_booking_id
    with pytest.raises(ValidationError):
        ServiceRequestResponse.model_validate(
            {
                **sr_common,
                "workflow_type": "customer_to_helper",
                "selected_service_category": "Furniture Moving",
                "canonical_category_key": "furniture_moving",
                "selected_booking_id": ObjectId(),
            }
        )

    # Booking cancellation statuses require cancelled_at
    for cancel_status in ("cancelled_by_requester", "cancelled_by_worker"):
        valid_cancel = BookingResponse.model_validate(
            _valid_booking_doc(
                status=cancel_status,
                service_request_id=ObjectId(),
                reviewed_by_requester=False,
            )
        )
        assert valid_cancel.cancelled_at == end

        bad_doc = _valid_booking_doc(
            status=cancel_status,
            service_request_id=ObjectId(),
            reviewed_by_requester=False,
        )
        bad_doc["cancelled_at"] = None
        with pytest.raises(ValidationError):
            BookingResponse.model_validate(bad_doc)
