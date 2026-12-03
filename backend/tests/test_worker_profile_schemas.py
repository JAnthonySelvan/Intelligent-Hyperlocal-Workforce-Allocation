"""Unit tests for MVP ServiceProviderProfile and HelperProfile Pydantic v2 schemas."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from bson import ObjectId
from pydantic import ValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.schemas.helper_profile import (
    HelperProfile,
    HelperProfileCreateRequest,
    HelperProfileResponse,
    HelperProfileUpdateRequest,
)
from backend.app.schemas.service_provider_profile import (
    ServiceProviderProfile,
    ServiceProviderProfileCreateRequest,
    ServiceProviderProfileResponse,
    ServiceProviderProfileUpdateRequest,
)
from backend.app.schemas.worker_common import GeoJsonPoint, WeeklyScheduleSlot


def test_valid_provider_profile_create_and_cold_start_response() -> None:
    create_req = ServiceProviderProfileCreateRequest(
        primary_category_key="electrician",
        category_keys=["electrician", "ac_technician", "electrician"],
        skills=["  MCB repair ", "Inverter wiring", "MCB repair"],
        bio="  Licensed residential electrician. ",
        experience_years=6.5,
        location=GeoJsonPoint(coordinates=(80.2565, 13.0067)),
        city="  Chennai ",
        locality=" Adyar ",
        location_zone="Urban",
        service_radius_km=12.0,
        weekly_schedule=[
            WeeklyScheduleSlot(day_of_week=1, start_time="08:00", end_time="20:00", is_off=False),
            WeeklyScheduleSlot(day_of_week=0, start_time="00:00", end_time="00:00", is_off=True),
        ],
        max_active_workload=3,
    )
    assert create_req.category_keys == ["electrician", "ac_technician"]
    assert create_req.skills == ["MCB repair", "Inverter wiring"]
    assert create_req.bio == "Licensed residential electrician."
    assert create_req.city == "Chennai"
    assert create_req.locality == "Adyar"

    now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
    cold_start_doc = {
        "_id": ObjectId("67501b000000000000000201"),
        "user_id": ObjectId("67501a000000000000000101"),
        "primary_category_key": "cleaning_service",
        "category_keys": ["cleaning_service"],
        "skills": ["Deep bathroom scrubbing"],
        "experience_years": 2.0,
        "verification_status": "pending",
        "location": {"type": "Point", "coordinates": [80.2565, 13.0067]},
        "city": "Chennai",
        "location_zone": "Urban",
        "service_radius_km": 10.0,
        "max_active_workload": 2,
        "created_at": now,
        "updated_at": now,
    }
    resp = ServiceProviderProfile.model_validate(cold_start_doc)
    assert isinstance(resp, ServiceProviderProfileResponse)
    assert resp.id == "67501b000000000000000201"
    assert resp.user_id == "67501a000000000000000101"
    assert resp.rating_average is None
    assert resp.rating_count == 0
    assert resp.completion_rate is None
    assert resp.avg_response_time_minutes is None
    assert resp.reliability_score is None
    assert resp.cancellation_rate == 0.0
    assert resp.current_workload == 0


def test_valid_helper_profile_create_sync_and_response() -> None:
    # Supplying skills only auto-syncs canonical skill_keys
    from_labels = HelperProfileCreateRequest(
        skills=["Furniture Moving", "Loading and Unloading"],
        experience_years=3.0,
        location=GeoJsonPoint(coordinates=(80.2206, 13.0358)),
        city="Chennai",
        locality="T. Nagar",
        location_zone="Urban",
        service_radius_km=15.0,
    )
    assert from_labels.skills == ["Furniture Moving", "Loading and Unloading"]
    assert from_labels.skill_keys == ["furniture_moving", "loading_and_unloading"]
    assert from_labels.preferred_workflows == ["customer_to_helper", "provider_to_helper"]

    # Supplying skill_keys only auto-syncs canonical labels (including M4-only categories)
    from_keys = HelperProfileCreateRequest(
        skill_keys=["event_setup", "packing_assistance"],
        preferred_workflows=["customer_to_helper"],
        experience_years=1.5,
        location=GeoJsonPoint(coordinates=(80.2206, 13.0358)),
        city="Chennai",
        location_zone="Semi-Urban",
    )
    assert from_keys.skills == ["Event Setup", "Packing Assistance"]

    now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
    helper_doc = {
        "_id": ObjectId("67501c000000000000000301"),
        "user_id": ObjectId("67501a000000000000000102"),
        "skills": ["Furniture Moving", "General Labour"],
        "skill_keys": ["furniture_moving", "general_labour"],
        "preferred_workflows": ["customer_to_helper", "provider_to_helper"],
        "experience_years": 3.0,
        "verification_status": "verified",
        "location": {"type": "Point", "coordinates": [80.2206, 13.0358]},
        "city": "Chennai",
        "locality": "T. Nagar",
        "location_zone": "Urban",
        "service_radius_km": 15.0,
        "is_available": True,
        "current_workload": 1,
        "max_active_workload": 4,
        "completed_jobs_count": 19,
        "cancelled_jobs_count": 1,
        "rating_average": 4.5,
        "rating_count": 14,
        "completion_rate": 0.95,
        "cancellation_rate": 0.05,
        "avg_response_time_minutes": 11.0,
        "reliability_score": 0.89,
        "is_deleted": False,
        "created_at": now,
        "updated_at": now,
    }
    resp = HelperProfile.model_validate(helper_doc)
    assert isinstance(resp, HelperProfileResponse)
    payload = json.loads(resp.model_dump_json())
    assert payload["id"] == "67501c000000000000000301"
    assert payload["user_id"] == "67501a000000000000000102"
    assert "_id" not in payload
    assert payload["rating_average"] == 4.5
    assert payload["location"] == {"type": "Point", "coordinates": [80.2206, 13.0358]}


@pytest.mark.parametrize(
    "bad_category",
    ["cleaning", "helper", "carpentry_assistance", "unknown_trade"],
)
def test_invalid_provider_category_rejected(bad_category: str) -> None:
    with pytest.raises(ValidationError):
        ServiceProviderProfileCreateRequest(
            primary_category_key=bad_category,  # type: ignore[arg-type]
            category_keys=[bad_category],  # type: ignore[list-item]
            skills=["General wiring"],
            experience_years=2.0,
            location=GeoJsonPoint(coordinates=(80.2, 13.0)),
            city="Chennai",
            location_zone="Urban",
        )


def test_provider_primary_must_be_in_category_keys() -> None:
    with pytest.raises(ValidationError):
        ServiceProviderProfileCreateRequest(
            primary_category_key="electrician",
            category_keys=["plumber"],
            skills=["Pipe fitting"],
            experience_years=2.0,
            location=GeoJsonPoint(coordinates=(80.2, 13.0)),
            city="Chennai",
            location_zone="Urban",
        )


@pytest.mark.parametrize(
    "bad_skill",
    ["Carpentry Assistance", "Helper", "Cleaning", "Cleaning Service", "Moving Boxes"],
)
def test_invalid_or_unapproved_helper_skill_rejected(bad_skill: str) -> None:
    with pytest.raises(ValidationError):
        HelperProfileCreateRequest(
            skills=[bad_skill],  # type: ignore[list-item]
            experience_years=1.0,
            location=GeoJsonPoint(coordinates=(80.2, 13.0)),
            city="Chennai",
            location_zone="Urban",
        )


def test_mismatched_helper_skills_and_keys_rejected() -> None:
    with pytest.raises(ValidationError):
        HelperProfileCreateRequest(
            skills=["Furniture Moving"],
            skill_keys=["gardening"],
            experience_years=1.0,
            location=GeoJsonPoint(coordinates=(80.2, 13.0)),
            city="Chennai",
            location_zone="Urban",
        )


@pytest.mark.parametrize(
    "bad_coords",
    [
        (181.0, 13.0),
        (-181.0, 13.0),
        (80.2, 91.0),
        (80.2, -91.0),
        (float("nan"), 13.0),
        (80.2, float("inf")),
        (True, False),
    ],
)
def test_invalid_geojson_coordinates_rejected(bad_coords: tuple[object, object]) -> None:
    with pytest.raises(ValidationError):
        GeoJsonPoint(coordinates=bad_coords)  # type: ignore[arg-type]


def test_negative_experience_workload_and_workload_cap_validation() -> None:
    with pytest.raises(ValidationError):
        HelperProfileCreateRequest(
            skills=["General Labour"],
            experience_years=-0.5,
            location=GeoJsonPoint(coordinates=(80.2, 13.0)),
            city="Chennai",
            location_zone="Urban",
        )

    now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
    base_helper = {
        "_id": ObjectId(),
        "user_id": ObjectId(),
        "skills": ["General Labour"],
        "skill_keys": ["general_labour"],
        "experience_years": 2.0,
        "location": {"type": "Point", "coordinates": [80.2, 13.0]},
        "city": "Chennai",
        "location_zone": "Urban",
        "max_active_workload": 2,
        "created_at": now,
        "updated_at": now,
    }

    with pytest.raises(ValidationError):
        HelperProfileResponse.model_validate({**base_helper, "current_workload": -1})

    # Workload exceeding configured max_active_workload must fail
    with pytest.raises(ValidationError):
        HelperProfileResponse.model_validate({**base_helper, "current_workload": 3})

    # Zero-star or inconsistent cold-start rating must fail; null preserves cold-start
    with pytest.raises(ValidationError):
        HelperProfileResponse.model_validate({**base_helper, "rating_average": 0.0})

    with pytest.raises(ValidationError):
        HelperProfileResponse.model_validate({**base_helper, "rating_count": 0, "rating_average": 4.2})

    cold_start = HelperProfileResponse.model_validate(base_helper)
    assert cold_start.rating_average is None
    assert cold_start.completion_rate is None
    assert cold_start.avg_response_time_minutes is None
    assert cold_start.reliability_score is None


@pytest.mark.parametrize(
    "forbidden_payload",
    [
        {"verification_status": "verified"},
        {"current_workload": 0},
        {"completed_jobs_count": 99},
        {"cancelled_jobs_count": 0},
        {"rating_average": 5.0},
        {"rating_count": 50},
        {"completion_rate": 1.0},
        {"cancellation_rate": 0.0},
        {"avg_response_time_minutes": 1.0},
        {"reliability_score": 0.99},
        {"is_deleted": False},
        {"user_id": str(ObjectId())},
    ],
)
def test_system_managed_fields_excluded_from_client_updates(
    forbidden_payload: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        ServiceProviderProfileUpdateRequest(**forbidden_payload)  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        HelperProfileUpdateRequest(**forbidden_payload)  # type: ignore[arg-type]


def test_valid_partial_updates_and_schedule_validation() -> None:
    provider_upd = ServiceProviderProfileUpdateRequest(is_available=False, service_radius_km=20.0)
    assert provider_upd.is_available is False
    assert provider_upd.service_radius_km == 20.0

    helper_upd = HelperProfileUpdateRequest(skill_keys=["gardening"])
    assert helper_upd.skills == ["Gardening"]
    assert helper_upd.skill_keys == ["gardening"]

    # Empty update payloads rejected
    with pytest.raises(ValidationError):
        ServiceProviderProfileUpdateRequest()
    with pytest.raises(ValidationError):
        HelperProfileUpdateRequest()

    # Invalid schedule ordering rejected when working day active
    with pytest.raises(ValidationError):
        WeeklyScheduleSlot(day_of_week=2, start_time="18:00", end_time="09:00", is_off=False)
