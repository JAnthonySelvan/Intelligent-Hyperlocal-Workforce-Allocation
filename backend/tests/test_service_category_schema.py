"""Focused unit tests for Task 6 ``service_categories`` Pydantic v2 schemas."""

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

import backend.app.schemas as schemas_pkg
from backend.app.schemas.service_category import (
    CANONICAL_CATEGORY_SPECS,
    ServiceCategory,
    ServiceCategoryCreateRequest,
    ServiceCategoryEscoReference,
    ServiceCategoryResponse,
    ServiceCategoryUpdateRequest,
)


def _cleaning_service_payload() -> dict[str, object]:
    return {
        "canonical_key": "cleaning_service",
        "display_name": "Cleaning Service",
        "worker_type": "service_provider",
        "description": "Residential and commercial deep cleaning, sanitization, and surface washing.",
        "supported_workflows": ["customer_to_provider"],
        "model1_label": "Cleaning",
        "model3_task_skill": None,
        "model4_category": "Cleaning Service",
        "model4_supported_workflows": ["customer_to_provider"],
        "esco_reference": {
            "occupations": ["domestic cleaner", "building cleaner", "furniture cleaner"],
            "skill_groups": ["S6.11", "S6.11.0", "S6.11.1"],
        },
        "is_active": True,
    }


def test_valid_service_category_creation_across_all_canonical_profiles() -> None:
    # 1. Skilled trade (cleaning_service with Model 1 "Cleaning" -> Model 4 "Cleaning Service")
    trade = ServiceCategoryCreateRequest(**_cleaning_service_payload())  # type: ignore[arg-type]
    assert trade.canonical_key == "cleaning_service"
    assert trade.worker_type == "service_provider"
    assert trade.model1_label == "Cleaning"
    assert trade.model3_task_skill is None
    assert trade.model4_category == "Cleaning Service"
    assert trade.model4_supported_workflows == ["customer_to_provider"]
    assert trade.esco_reference is not None
    assert trade.esco_reference.occupations == [
        "domestic cleaner",
        "building cleaner",
        "furniture cleaner",
    ]

    # 2. Dual-workflow helper skill supported in M3 and M4
    clean_helper = ServiceCategoryCreateRequest(
        canonical_key="cleaning_assistance",
        display_name="Cleaning Assistance",
        worker_type="helper",
        description="  Mopping, sweeping, and general post-work cleanup support. ",
        supported_workflows=["customer_to_helper", "provider_to_helper", "customer_to_helper"],
        model1_label="Helper",
        model3_task_skill="Cleaning Assistance",
        model4_category="Cleaning Assistance",
        model4_supported_workflows=["customer_to_helper", "provider_to_helper"],
    )
    assert clean_helper.supported_workflows == ["customer_to_helper", "provider_to_helper"]
    assert clean_helper.description == "Mopping, sweeping, and general post-work cleanup support."
    assert clean_helper.is_active is True

    # 3. Model 3 supported, Model 4 unsupported helper categories (Electrical / Plumbing Assistance)
    elec_assist = ServiceCategoryCreateRequest(
        canonical_key="electrical_assistance",
        display_name="Electrical Assistance",
        worker_type="helper",
        description="Basic helper assistance carrying conduits and tools for electricians.",
        supported_workflows=["customer_to_helper", "provider_to_helper"],
        model1_label=None,
        model3_task_skill="Electrical Assistance",
        model4_category=None,
        model4_supported_workflows=[],
    )
    assert elec_assist.model3_task_skill == "Electrical Assistance"
    assert elec_assist.model4_category is None
    assert elec_assist.model4_supported_workflows == []

    # 4. Model 4 supported, Model 3 unsupported helper tasks (Event Setup / Packing Assistance)
    event_setup = ServiceCategoryCreateRequest(
        canonical_key="event_setup",
        display_name="Event Setup",
        worker_type="helper",
        description="Arranging chairs, tables, and function stage props manually.",
        supported_workflows=["customer_to_helper", "provider_to_helper"],
        model1_label="Helper",
        model3_task_skill=None,
        model4_category="Event Setup",
        model4_supported_workflows=["customer_to_helper", "provider_to_helper"],
    )
    assert event_setup.model3_task_skill is None
    assert event_setup.model4_category == "Event Setup"

    # 5. provider_to_helper-only helper category (model1_label=None)
    p2h_only = ServiceCategoryCreateRequest(
        canonical_key="construction_assistance",
        display_name="Construction Assistance",
        worker_type="helper",
        description="Manual site material handling and masonry support for contractors.",
        supported_workflows=["provider_to_helper"],
        model1_label=None,
        model3_task_skill="Construction Assistance",
        model4_category="Construction Assistance",
        model4_supported_workflows=["provider_to_helper"],
    )
    assert p2h_only.supported_workflows == ["provider_to_helper"]
    assert p2h_only.model1_label is None

    # All 17 canonical categories exist in specification map (6 provider trades + 11 helper skills)
    assert len(CANONICAL_CATEGORY_SPECS) == 17


@pytest.mark.parametrize(
    ("bad_key", "bad_display", "worker_type", "workflows"),
    [
        ("cleaning", "Cleaning", "service_provider", ["customer_to_provider"]),
        ("helper", "Helper", "helper", ["customer_to_helper"]),
        ("helper_unspecified", "Helper", "helper", ["customer_to_helper"]),
        ("out_of_scope", "Out-of-Scope", "service_provider", ["customer_to_provider"]),
        ("carpentry_assistance", "Carpentry Assistance", "helper", ["provider_to_helper"]),
        ("Electrician", "Electrician", "service_provider", ["customer_to_provider"]),
        ("moving-boxes", "Moving Boxes", "helper", ["customer_to_helper"]),
    ],
)
def test_invalid_or_unsupported_category_keys_and_labels_rejected(
    bad_key: str,
    bad_display: str,
    worker_type: str,
    workflows: list[str],
) -> None:
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            canonical_key=bad_key,
            display_name=bad_display,  # type: ignore[arg-type]
            worker_type=worker_type,  # type: ignore[arg-type]
            description="Unsupported or non-canonical category value test.",
            supported_workflows=workflows,  # type: ignore[arg-type]
            model4_supported_workflows=[],
        )


def test_provider_vs_helper_and_model_compatibility_constraints() -> None:
    # Cannot assign helper worker_type to a skilled trade or provider worker_type to a helper skill
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            **{**_cleaning_service_payload(), "worker_type": "helper"}  # type: ignore[arg-type]
        )
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            canonical_key="cleaning_assistance",
            display_name="Cleaning Assistance",
            worker_type="service_provider",
            description="Invalid worker_type for helper cleaning assistance.",
            supported_workflows=["customer_to_helper"],
            model4_category="Cleaning Assistance",
            model4_supported_workflows=["customer_to_helper"],
        )

    # Cannot conflate Cleaning Service (M1="Cleaning") and Cleaning Assistance
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            **{**_cleaning_service_payload(), "model4_category": "Cleaning"}  # type: ignore[arg-type]
        )
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            **{**_cleaning_service_payload(), "model1_label": "Cleaning Service"}  # type: ignore[arg-type]
        )
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            canonical_key="cleaning_service",
            display_name="Cleaning",  # type: ignore[arg-type]
            worker_type="service_provider",
            description="Cannot use ambiguous Model 1 Cleaning label as display_name.",
            supported_workflows=["customer_to_provider"],
            model1_label="Cleaning",
            model4_category="Cleaning Service",
            model4_supported_workflows=["customer_to_provider"],
        )

    # Cannot mix customer_to_provider with helper workflows or violate workflow-specific bounds
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            **{
                **_cleaning_service_payload(),
                "supported_workflows": ["customer_to_provider", "customer_to_helper"],
            }  # type: ignore[arg-type]
        )
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            canonical_key="construction_assistance",
            display_name="Construction Assistance",
            worker_type="helper",
            description="Construction assistance is invalid in customer_to_helper.",
            supported_workflows=["customer_to_helper"],
            model3_task_skill="Construction Assistance",
            model4_category="Construction Assistance",
            model4_supported_workflows=["customer_to_helper"],
        )
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            canonical_key="construction_assistance",
            display_name="Construction Assistance",
            worker_type="helper",
            description="p2h-only sub-skill must keep model1_label null.",
            supported_workflows=["provider_to_helper"],
            model1_label="Helper",
            model3_task_skill="Construction Assistance",
            model4_category="Construction Assistance",
            model4_supported_workflows=["provider_to_helper"],
        )
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            canonical_key="furniture_moving",
            display_name="Furniture Moving",
            worker_type="helper",
            description="Furniture Moving is unsupported by Model 4 in provider_to_helper.",
            supported_workflows=["customer_to_helper"],
            model3_task_skill="Furniture Moving",
            model4_category="Furniture Moving",
            model4_supported_workflows=["provider_to_helper"],
        )

    # Reject Model 3 for trades/Event Setup/Packing Assistance, and Model 4 for Electrical Assistance
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            canonical_key="event_setup",
            display_name="Event Setup",
            worker_type="helper",
            description="Event Setup is not in Model 3 TASK_SKILLS.",
            supported_workflows=["customer_to_helper"],
            model3_task_skill="Event Setup",  # type: ignore[arg-type]
            model4_category="Event Setup",
            model4_supported_workflows=["customer_to_helper"],
        )
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            canonical_key="electrical_assistance",
            display_name="Electrical Assistance",
            worker_type="helper",
            description="Electrical Assistance is unsupported by Model 4.",
            supported_workflows=["customer_to_helper"],
            model3_task_skill="Electrical Assistance",
            model4_category="Electrical Assistance",  # type: ignore[arg-type]
            model4_supported_workflows=[],
        )
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            canonical_key="plumbing_assistance",
            display_name="Plumbing Assistance",
            worker_type="helper",
            description="Plumbing Assistance cannot list Model 4 workflows.",
            supported_workflows=["customer_to_helper"],
            model3_task_skill="Plumbing Assistance",
            model4_category=None,
            model4_supported_workflows=["customer_to_helper"],
        )
    with pytest.raises(ValidationError):
        ServiceCategoryCreateRequest(
            canonical_key="electrician",
            display_name="Electrician",
            worker_type="service_provider",
            description="M4 category requires non-empty model4_supported_workflows pairing.",
            supported_workflows=["customer_to_provider"],
            model1_label="Electrician",
            model4_category="Electrician",
            model4_supported_workflows=[],
        )


def test_required_fields_system_protection_and_esco_validation() -> None:
    payload = _cleaning_service_payload()

    for required_field in (
        "canonical_key",
        "display_name",
        "worker_type",
        "description",
        "supported_workflows",
        "model4_supported_workflows",
    ):
        incomplete = {k: v for k, v in payload.items() if k != required_field}
        with pytest.raises(ValidationError):
            ServiceCategoryCreateRequest(**incomplete)  # type: ignore[arg-type]

    # Empty ESCO reference or extra ESCO fields rejected
    with pytest.raises(ValidationError):
        ServiceCategoryEscoReference(occupations=[], skill_groups=[])
    with pytest.raises(ValidationError):
        ServiceCategoryEscoReference(occupations=["electrician"], unknown="bad")  # type: ignore[call-arg]

    # System-managed fields forbidden on CreateRequest
    for forbidden in ("_id", "id", "created_at", "updated_at"):
        with pytest.raises(ValidationError):
            ServiceCategoryCreateRequest(**{**payload, forbidden: "forbidden"})  # type: ignore[arg-type]


def test_update_validation_and_system_field_protection() -> None:
    # Empty updates rejected
    with pytest.raises(ValidationError):
        ServiceCategoryUpdateRequest()

    # Non-nullable updates cannot be null
    for non_null_field in (
        "display_name",
        "description",
        "supported_workflows",
        "model4_supported_workflows",
        "is_active",
    ):
        with pytest.raises(ValidationError):
            ServiceCategoryUpdateRequest(**{non_null_field: None})  # type: ignore[arg-type]

    # System-managed and immutable identity/partition fields forbidden on update
    for forbidden_payload in (
        {"_id": str(ObjectId())},
        {"id": str(ObjectId())},
        {"canonical_key": "plumber"},
        {"worker_type": "helper"},
        {"created_at": datetime.now(timezone.utc)},
        {"updated_at": datetime.now(timezone.utc)},
    ):
        with pytest.raises(ValidationError):
            ServiceCategoryUpdateRequest(**forbidden_payload)  # type: ignore[arg-type]

    # Valid updates (soft disable, clearing optional fields, updating ESCO/M4 workflows)
    soft_disable = ServiceCategoryUpdateRequest(is_active=False)
    assert soft_disable.is_active is False

    m4_toggle_off = ServiceCategoryUpdateRequest(
        description="  Updated scope for cleaning assistance tasks. ",
        model4_category=None,
        model4_supported_workflows=[],
        esco_reference=None,
    )
    assert m4_toggle_off.description == "Updated scope for cleaning assistance tasks."
    assert m4_toggle_off.model4_category is None
    assert m4_toggle_off.model4_supported_workflows == []

    narrow_workflows = ServiceCategoryUpdateRequest(
        supported_workflows=["customer_to_helper"],
        model4_category="Cleaning Assistance",
        model4_supported_workflows=["customer_to_helper"],
    )
    assert narrow_workflows.supported_workflows == ["customer_to_helper"]
    assert narrow_workflows.model4_supported_workflows == ["customer_to_helper"]

    # Invalid update cross-checks
    with pytest.raises(ValidationError):
        ServiceCategoryUpdateRequest(
            supported_workflows=["customer_to_helper"],
            model4_category="Cleaning Assistance",
            model4_supported_workflows=["customer_to_helper", "provider_to_helper"],
        )
    with pytest.raises(ValidationError):
        ServiceCategoryUpdateRequest(
            display_name="Cleaning",  # type: ignore[arg-type]
        )


def test_response_objectid_serialization_and_exports() -> None:
    now = datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc)
    oid = ObjectId("67501d000000000000000401")
    doc = {
        "_id": oid,
        **_cleaning_service_payload(),
        "created_at": now,
        "updated_at": now,
    }

    resp = ServiceCategory.model_validate(doc)
    assert isinstance(resp, ServiceCategoryResponse)
    assert resp.id == "67501d000000000000000401"
    assert isinstance(resp.id, str)

    serialized = json.loads(resp.model_dump_json())
    assert serialized["id"] == "67501d000000000000000401"
    assert "_id" not in serialized
    assert serialized["canonical_key"] == "cleaning_service"

    # Reject invalid ObjectIds
    with pytest.raises(ValidationError):
        ServiceCategoryResponse.model_validate({**doc, "_id": "not-an-objectid"})

    # Verify package exports cleanly
    for symbol in (
        "ServiceCategory",
        "ServiceCategoryCreateRequest",
        "ServiceCategoryUpdateRequest",
        "ServiceCategoryResponse",
        "ServiceCategoryEscoReference",
        "ServiceCategoryWorkerType",
    ):
        assert symbol in schemas_pkg.__all__
        assert hasattr(schemas_pkg, symbol)
