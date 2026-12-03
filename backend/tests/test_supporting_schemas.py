"""Focused unit tests for Task 4 supporting Pydantic v2 schemas:
HelperRequirement, HelperApplication, Review, Notification, Conversation, and Message.
"""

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

from backend.app.schemas.conversation import (
    Conversation,
    ConversationCreateRequest,
    ConversationResponse,
    ConversationStatusUpdateRequest,
)
from backend.app.schemas.helper_application import (
    HelperApplication,
    HelperApplicationCreateRequest,
    HelperApplicationResponse,
    HelperApplicationStatusUpdateRequest,
)
from backend.app.schemas.helper_requirement import (
    HelperRequirement,
    HelperRequirementCreateRequest,
    HelperRequirementResponse,
    HelperRequirementUpdateRequest,
)
from backend.app.schemas.message import Message, MessageCreateRequest, MessageResponse
from backend.app.schemas.notification import (
    Notification,
    NotificationReadUpdateRequest,
    NotificationResponse,
)
from backend.app.schemas.review import (
    Review,
    ReviewCreateRequest,
    ReviewResponse,
    ReviewUpdateRequest,
)
from backend.app.schemas.service_request import ServiceRequestAddress
from backend.app.schemas.worker_common import GeoJsonPoint


def _times() -> tuple[datetime, datetime, datetime, datetime]:
    now = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)
    deadline = now + timedelta(hours=12)
    start = now + timedelta(days=1)
    end = start + timedelta(hours=4)
    return now, deadline, start, end


def _address() -> ServiceRequestAddress:
    return ServiceRequestAddress(
        city="Chennai",
        locality="Guindy",
        postal_code="600032",
        street_line="14 Sample Cross Street",
        location_zone="Urban",
    )


# ---------------------------------------------------------------------------
# HelperRequirement Tests
# ---------------------------------------------------------------------------


def test_helper_requirement_valid_customer_and_provider_workflows() -> None:
    now, deadline, start, end = _times()

    # provider_to_helper with parent_booking_id and auto-synced label
    p2h = HelperRequirementCreateRequest(
        workflow_type="provider_to_helper",
        parent_booking_id=ObjectId("67501f000000000000000601"),
        title="Need 2 helpers for conduit cable loading",
        description="Load electrical cable rolls and assist during residential rewiring.",
        required_skill_key="loading_and_unloading",
        additional_skill_keys=["general_labour", "loading_and_unloading"],
        number_of_workers=2,
        task_complexity="Medium",
        expected_duration_hours=4.0,
        urgency="Normal",
        material_required=False,
        location=GeoJsonPoint(coordinates=(80.2496, 13.0102)),
        address=_address(),
        scheduled_start=start,
        scheduled_end=end,
        application_deadline=deadline,
    )
    assert p2h.required_skill_label == "Loading and Unloading"
    assert p2h.additional_skill_keys == ["general_labour"]

    # customer_to_helper with optional source_service_request_id
    c2h = HelperRequirementCreateRequest(
        workflow_type="customer_to_helper",
        source_service_request_id=ObjectId(),
        title="Need helpers for shifting furniture",
        description="Move sofa and dining table between two apartments.",
        required_skill_label="Furniture Moving",
        number_of_workers=2,
        task_complexity="Medium",
        expected_duration_hours=3.0,
        urgency="Normal",
        material_required=False,
        location=GeoJsonPoint(coordinates=(80.2496, 13.0102)),
        address=_address(),
        scheduled_start=start,
        scheduled_end=end,
    )
    assert c2h.required_skill_key == "furniture_moving"

    # Full response serialization with ObjectId -> str conversion
    resp = HelperRequirement.model_validate(
        {
            "_id": ObjectId("675020000000000000000701"),
            "workflow_type": "provider_to_helper",
            "requester_id": ObjectId("67501a000000000000000101"),
            "requester_role": "provider",
            "parent_booking_id": ObjectId("67501f000000000000000601"),
            "title": "Need 2 helpers for conduit cable loading",
            "description": "Load electrical cable rolls and assist during residential rewiring.",
            "required_skill_key": "loading_and_unloading",
            "required_skill_label": "Loading and Unloading",
            "number_of_workers": 2,
            "filled_workers_count": 1,
            "task_complexity": "Medium",
            "expected_duration_hours": 4.0,
            "urgency": "Normal",
            "material_required": False,
            "location": {"type": "Point", "coordinates": [80.2496, 13.0102]},
            "address": _address().model_dump(),
            "scheduled_start": start,
            "scheduled_end": end,
            "application_deadline": deadline,
            "status": "partially_filled",
            "created_at": now,
            "updated_at": now,
        }
    )
    payload = json.loads(resp.model_dump_json())
    assert payload["id"] == "675020000000000000000701"
    assert payload["parent_booking_id"] == "67501f000000000000000601"
    assert "_id" not in payload


def test_helper_requirement_rejects_invalid_workflows_skills_and_system_fields() -> None:
    now, _, start, end = _times()
    base = dict(
        title="Valid helper title here",
        description="Detailed helper task description of sufficient length.",
        number_of_workers=2,
        task_complexity="Low",
        expected_duration_hours=2.0,
        urgency="Normal",
        material_required=False,
        location=GeoJsonPoint(coordinates=(80.25, 13.01)),
        address=_address(),
        scheduled_start=start,
        scheduled_end=end,
    )

    # Reject customer_to_provider on HelperRequirement
    with pytest.raises(ValidationError):
        HelperRequirementCreateRequest(
            workflow_type="customer_to_provider",  # type: ignore[arg-type]
            required_skill_key="electrician",
            **base,
        )

    # Reject customer_to_helper-only skill in provider_to_helper and vice-versa
    with pytest.raises(ValidationError):
        HelperRequirementCreateRequest(
            workflow_type="provider_to_helper",
            required_skill_key="furniture_moving",
            **base,
        )
    with pytest.raises(ValidationError):
        HelperRequirementCreateRequest(
            workflow_type="customer_to_helper",
            required_skill_key="construction_assistance",
            **base,
        )

    # Reject parent_booking_id in customer_to_helper and source_service_request_id in provider_to_helper
    with pytest.raises(ValidationError):
        HelperRequirementCreateRequest(
            workflow_type="customer_to_helper",
            parent_booking_id=ObjectId(),
            required_skill_key="general_labour",
            **base,
        )
    with pytest.raises(ValidationError):
        HelperRequirementCreateRequest(
            workflow_type="provider_to_helper",
            source_service_request_id=ObjectId(),
            required_skill_key="general_labour",
            **base,
        )

    # Reject unapproved skills / blank additional skills / bad deadlines / system fields / empty updates
    with pytest.raises(ValidationError):
        HelperRequirementCreateRequest(
            workflow_type="provider_to_helper",
            required_skill_key="carpentry_assistance",
            **base,
        )
    with pytest.raises(ValidationError):
        HelperRequirementCreateRequest(
            workflow_type="provider_to_helper",
            required_skill_key="general_labour",
            additional_skill_keys=[""],
            **base,
        )
    with pytest.raises(ValidationError):
        HelperRequirementCreateRequest(
            workflow_type="provider_to_helper",
            required_skill_key="general_labour",
            application_deadline=start + timedelta(minutes=1),
            **{k: v for k, v in base.items()},
        )
    with pytest.raises(ValidationError):
        HelperRequirementCreateRequest(
            workflow_type="provider_to_helper",
            required_skill_key="general_labour",
            filled_workers_count=1,  # type: ignore[call-arg]
            **base,
        )
    with pytest.raises(ValidationError):
        HelperRequirementUpdateRequest()
    with pytest.raises(ValidationError):
        HelperRequirementUpdateRequest(status="filled")  # type: ignore[call-arg]

    # Response rejects filled > number_of_workers
    with pytest.raises(ValidationError):
        HelperRequirementResponse.model_validate(
            {
                "_id": ObjectId(),
                "workflow_type": "provider_to_helper",
                "requester_id": ObjectId(),
                "requester_role": "provider",
                "title": "Need helpers for work",
                "description": "Load construction materials on site.",
                "required_skill_key": "general_labour",
                "required_skill_label": "General Labour",
                "number_of_workers": 2,
                "filled_workers_count": 3,
                "task_complexity": "Low",
                "expected_duration_hours": 2.0,
                "urgency": "Normal",
                "material_required": False,
                "location": {"type": "Point", "coordinates": [80.25, 13.01]},
                "address": _address().model_dump(),
                "scheduled_start": start,
                "scheduled_end": end,
                "status": "open",
                "created_at": now,
                "updated_at": now,
            }
        )


# ---------------------------------------------------------------------------
# HelperApplication Tests
# ---------------------------------------------------------------------------


def test_helper_application_statuses_references_and_security() -> None:
    now = datetime(2026, 12, 3, 15, 40, tzinfo=timezone.utc)
    req_id = ObjectId()
    requester_id = ObjectId()
    helper_id = ObjectId()
    profile_id = ObjectId()
    booking_id = ObjectId()

    # Valid apply vs invite payloads
    applied = HelperApplicationCreateRequest(
        requirement_id=req_id,
        initiator_type="helper_applied",
        cover_note="  Available on time ",
    )
    assert applied.cover_note == "Available on time"

    invited = HelperApplicationCreateRequest(
        requirement_id=req_id,
        initiator_type="requester_invited",
        helper_id=helper_id,
    )
    assert invited.helper_id == str(helper_id)

    # Helper cannot spoof helper_id when applying; invite must provide helper_id
    with pytest.raises(ValidationError):
        HelperApplicationCreateRequest(
            requirement_id=req_id,
            initiator_type="helper_applied",
            helper_id=helper_id,
        )
    with pytest.raises(ValidationError):
        HelperApplicationCreateRequest(
            requirement_id=req_id,
            initiator_type="requester_invited",
        )

    # System fields forbidden & empty transition rejected
    with pytest.raises(ValidationError):
        HelperApplicationCreateRequest(
            requirement_id=req_id,
            initiator_type="helper_applied",
            status="accepted",  # type: ignore[call-arg]
        )
    with pytest.raises(ValidationError):
        HelperApplicationStatusUpdateRequest()  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        HelperApplicationStatusUpdateRequest(status="pending")  # type: ignore[arg-type]

    # All approved application statuses including 'cancelled'
    for app_status in (
        "pending",
        "invited",
        "shortlisted",
        "accepted",
        "rejected",
        "withdrawn",
        "cancelled",
        "expired",
    ):
        app = HelperApplication.model_validate(
            {
                "_id": ObjectId("675021000000000000000801"),
                "requirement_id": req_id,
                "requester_id": requester_id,
                "helper_id": helper_id,
                "helper_profile_id": profile_id,
                "initiator_type": "helper_applied",
                "status": app_status,
                "booking_id": booking_id if app_status in {"accepted", "cancelled"} else None,
                "created_at": now,
                "updated_at": now,
            }
        )
        assert app.status == app_status
        assert app.id == "675021000000000000000801"

    # Accepted without booking_id or pre-acceptance with booking_id or self-application rejected
    with pytest.raises(ValidationError):
        HelperApplicationResponse.model_validate(
            {
                "_id": ObjectId(),
                "requirement_id": req_id,
                "requester_id": requester_id,
                "helper_id": helper_id,
                "helper_profile_id": profile_id,
                "initiator_type": "helper_applied",
                "status": "accepted",
                "booking_id": None,
                "created_at": now,
                "updated_at": now,
            }
        )
    with pytest.raises(ValidationError):
        HelperApplicationResponse.model_validate(
            {
                "_id": ObjectId(),
                "requirement_id": req_id,
                "requester_id": requester_id,
                "helper_id": helper_id,
                "helper_profile_id": profile_id,
                "initiator_type": "helper_applied",
                "status": "pending",
                "booking_id": booking_id,
                "created_at": now,
                "updated_at": now,
            }
        )
    with pytest.raises(ValidationError):
        HelperApplicationResponse.model_validate(
            {
                "_id": ObjectId(),
                "requirement_id": req_id,
                "requester_id": requester_id,
                "helper_id": requester_id,
                "helper_profile_id": profile_id,
                "initiator_type": "helper_applied",
                "status": "pending",
                "created_at": now,
                "updated_at": now,
            }
        )


# ---------------------------------------------------------------------------
# Review Tests
# ---------------------------------------------------------------------------


def test_review_rating_boundaries_fields_and_security() -> None:
    now = datetime(2026, 12, 4, 6, 45, tzinfo=timezone.utc)
    bk_id = ObjectId("67501f000000000000000601")

    valid = ReviewCreateRequest(
        booking_id=bk_id,
        rating=5,
        comment="  Prompt work ",
        tags=["Punctual", "punctual", "clean_work"],
    )
    assert valid.tags == ["punctual", "clean_work"]
    assert valid.comment == "Prompt work"

    # Boundary and invalid ratings (0, 6, float, bool)
    for boundary in (1, 5):
        assert ReviewCreateRequest(booking_id=bk_id, rating=boundary).rating == boundary
    for bad_rating in (0, 6, -1, 4.5, True):
        with pytest.raises(ValidationError):
            ReviewCreateRequest(booking_id=bk_id, rating=bad_rating)  # type: ignore[arg-type]

    # System fields forbidden & empty update rejected
    with pytest.raises(ValidationError):
        ReviewCreateRequest(booking_id=bk_id, rating=4, reviewer_id=ObjectId())  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        ReviewUpdateRequest()
    with pytest.raises(ValidationError):
        ReviewUpdateRequest(is_visible=False)  # type: ignore[call-arg]

    rev = Review.model_validate(
        {
            "_id": ObjectId("675022000000000000000901"),
            "booking_id": bk_id,
            "workflow_type": "customer_to_provider",
            "canonical_category_key": "electrician",
            "reviewer_id": ObjectId(),
            "reviewee_id": ObjectId(),
            "worker_role": "provider",
            "worker_profile_id": ObjectId(),
            "rating": 5,
            "comment": "Fast repair",
            "tags": ["punctual"],
            "is_visible": True,
            "created_at": now,
            "updated_at": now,
        }
    )
    assert json.loads(rev.model_dump_json())["id"] == "675022000000000000000901"

    # Self-review rejected
    with pytest.raises(ValidationError):
        same_user = ObjectId()
        ReviewResponse.model_validate(
            {
                "_id": ObjectId(),
                "booking_id": bk_id,
                "workflow_type": "customer_to_provider",
                "canonical_category_key": "electrician",
                "reviewer_id": same_user,
                "reviewee_id": same_user,
                "worker_role": "provider",
                "worker_profile_id": ObjectId(),
                "rating": 5,
                "created_at": now,
                "updated_at": now,
            }
        )


# ---------------------------------------------------------------------------
# Notification Tests
# ---------------------------------------------------------------------------


def test_notification_types_read_state_and_validation() -> None:
    now = datetime(2026, 12, 3, 15, 40, tzinfo=timezone.utc)
    read_upd = NotificationReadUpdateRequest(is_read=True)
    assert read_upd.is_read is True

    with pytest.raises(ValidationError):
        NotificationReadUpdateRequest()  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        NotificationReadUpdateRequest(is_read=True, read_at=now)  # type: ignore[call-arg]

    notif = Notification.model_validate(
        {
            "_id": ObjectId("675023000000000000001001"),
            "recipient_id": ObjectId(),
            "notification_type": "application_received",
            "title": "New helper application",
            "body": "A verified helper applied for your task.",
            "reference_type": "helper_requirement",
            "reference_id": ObjectId("675020000000000000000701"),
            "is_read": False,
            "read_at": None,
            "expires_at": now + timedelta(days=90),
            "created_at": now,
        }
    )
    assert notif.id == "675023000000000000001001"

    # Invalid type, dangling reference half-pair, and read_at mismatch rejected
    with pytest.raises(ValidationError):
        NotificationResponse.model_validate(
            {
                "_id": ObjectId(),
                "recipient_id": ObjectId(),
                "notification_type": "sms_blast",
                "title": "Alert",
                "body": "Body",
                "created_at": now,
            }
        )
    with pytest.raises(ValidationError):
        NotificationResponse.model_validate(
            {
                "_id": ObjectId(),
                "recipient_id": ObjectId(),
                "notification_type": "booking_created",
                "title": "Alert",
                "body": "Body",
                "reference_type": "booking",
                "reference_id": None,
                "created_at": now,
            }
        )
    with pytest.raises(ValidationError):
        NotificationResponse.model_validate(
            {
                "_id": ObjectId(),
                "recipient_id": ObjectId(),
                "notification_type": "booking_created",
                "title": "Alert",
                "body": "Body",
                "is_read": True,
                "read_at": None,
                "created_at": now,
            }
        )


# ---------------------------------------------------------------------------
# Conversation & Message Tests
# ---------------------------------------------------------------------------


def test_conversation_participants_context_and_serialization() -> None:
    now = datetime(2026, 12, 3, 12, 6, tzinfo=timezone.utc)
    u_high = ObjectId("67501a000000000000000105")
    u_low = ObjectId("67501a000000000000000100")
    bk_id = ObjectId("67501f000000000000000601")

    # Automatically normalizes sorted participant order
    conv_create = ConversationCreateRequest(
        participant_ids=[u_high, u_low],
        context_type="booking",
        booking_id=bk_id,
    )
    assert conv_create.participant_ids == [str(u_low), str(u_high)]

    # Duplicate or wrong number of participants rejected
    with pytest.raises(ValidationError):
        ConversationCreateRequest(
            participant_ids=[u_low, u_low],
            context_type="booking",
            booking_id=bk_id,
        )
    with pytest.raises(ValidationError):
        ConversationCreateRequest(
            participant_ids=[u_low],
            context_type="booking",
            booking_id=bk_id,
        )

    # Wrong context ref pairing & system fields rejected
    with pytest.raises(ValidationError):
        ConversationCreateRequest(
            participant_ids=[u_low, u_high],
            context_type="booking",
            helper_requirement_id=ObjectId(),
        )
    with pytest.raises(ValidationError):
        ConversationCreateRequest(
            participant_ids=[u_low, u_high],
            context_type="booking",
            booking_id=bk_id,
            status="closed",  # type: ignore[call-arg]
        )
    with pytest.raises(ValidationError):
        ConversationStatusUpdateRequest()  # type: ignore[call-arg]

    conv_resp = Conversation.model_validate(
        {
            "_id": ObjectId("675024000000000000001101"),
            "participant_ids": [u_high, u_low],
            "context_type": "booking",
            "booking_id": bk_id,
            "helper_requirement_id": None,
            "status": "active",
            "last_message_preview": {
                "message_id": ObjectId(),
                "sender_id": u_low,
                "text_preview": "Arriving in 15 minutes",
                "sent_at": now,
            },
            "unread_counts": {str(u_high): 1, str(u_low): 0},
            "last_message_at": now,
            "created_at": now,
            "updated_at": now,
        }
    )
    assert conv_resp.participant_ids == [str(u_low), str(u_high)]
    assert json.loads(conv_resp.model_dump_json())["id"] == "675024000000000000001101"

    # Sender in preview must be a participant; negative or unknown unread key rejected
    with pytest.raises(ValidationError):
        ConversationResponse.model_validate(
            {
                "_id": ObjectId(),
                "participant_ids": [u_low, u_high],
                "context_type": "booking",
                "booking_id": bk_id,
                "last_message_preview": {
                    "message_id": ObjectId(),
                    "sender_id": ObjectId(),
                    "text_preview": "Intruder",
                    "sent_at": now,
                },
                "unread_counts": {str(u_low): 0},
                "last_message_at": now,
                "created_at": now,
                "updated_at": now,
            }
        )


def test_message_content_type_and_serialization() -> None:
    now = datetime(2026, 12, 4, 4, 15, tzinfo=timezone.utc)
    conv_id = ObjectId("675024000000000000001101")
    sender_id = ObjectId("67501a000000000000000101")

    msg_create = MessageCreateRequest(
        conversation_id=conv_id,
        body="  Arriving at the main gate. ",
    )
    assert msg_create.body == "Arriving at the main gate."
    assert msg_create.message_type == "text"

    # Empty body, >2000 chars, invalid/system create type, or system fields rejected
    with pytest.raises(ValidationError):
        MessageCreateRequest(conversation_id=conv_id, body="   ")
    with pytest.raises(ValidationError):
        MessageCreateRequest(conversation_id=conv_id, body="x" * 2001)
    with pytest.raises(ValidationError):
        MessageCreateRequest(
            conversation_id=conv_id,
            message_type="system",  # type: ignore[arg-type]
            body="System spoof",
        )
    with pytest.raises(ValidationError):
        MessageCreateRequest(
            conversation_id=conv_id,
            body="Hello",
            sender_id=sender_id,  # type: ignore[call-arg]
        )

    msg_resp = Message.model_validate(
        {
            "_id": ObjectId("675025000000000000001201"),
            "conversation_id": conv_id,
            "sender_id": sender_id,
            "message_type": "system",
            "body": "Booking confirmed.",
            "read_by_user_ids": [sender_id, sender_id],
            "is_deleted": False,
            "created_at": now,
        }
    )
    assert isinstance(msg_resp, MessageResponse)
    assert msg_resp.read_by_user_ids == [str(sender_id)]
    assert json.loads(msg_resp.model_dump_json())["id"] == "675025000000000000001201"


def test_supporting_schemas_reject_invalid_objectid_references() -> None:
    _, _, start, end = _times()
    with pytest.raises(ValidationError):
        HelperRequirementCreateRequest(
            workflow_type="provider_to_helper",
            parent_booking_id="bad-object-id",
            title="Valid helper title",
            description="Detailed helper task description of sufficient length.",
            required_skill_key="general_labour",
            number_of_workers=1,
            task_complexity="Low",
            expected_duration_hours=2.0,
            urgency="Normal",
            material_required=False,
            location=GeoJsonPoint(coordinates=(80.25, 13.01)),
            address=_address(),
            scheduled_start=start,
            scheduled_end=end,
        )

    with pytest.raises(ValidationError):
        HelperApplicationCreateRequest(
            requirement_id="not-valid-oid",
            initiator_type="helper_applied",
        )

    with pytest.raises(ValidationError):
        ReviewCreateRequest(booking_id="not-valid-oid", rating=4)

    with pytest.raises(ValidationError):
        MessageCreateRequest(conversation_id="not-valid-oid", body="Hello")


def test_notification_expiry_and_conversation_unread_validation() -> None:
    now = datetime(2026, 12, 3, 15, 40, tzinfo=timezone.utc)
    u1 = ObjectId("67501a000000000000000100")
    u2 = ObjectId("67501a000000000000000105")
    bk_id = ObjectId("67501f000000000000000601")

    with pytest.raises(ValidationError):
        NotificationResponse.model_validate(
            {
                "_id": ObjectId(),
                "recipient_id": u1,
                "notification_type": "review_reminder",
                "title": "Rate your service",
                "body": "Leave a review for your completed booking.",
                "is_read": False,
                "expires_at": now,
                "created_at": now,
            }
        )

    with pytest.raises(ValidationError):
        ConversationResponse.model_validate(
            {
                "_id": ObjectId(),
                "participant_ids": [u1, u2],
                "context_type": "booking",
                "booking_id": bk_id,
                "unread_counts": {str(u1): -1},
                "last_message_at": now,
                "created_at": now,
                "updated_at": now,
            }
        )

    with pytest.raises(ValidationError):
        ConversationResponse.model_validate(
            {
                "_id": ObjectId(),
                "participant_ids": [u1, u2],
                "context_type": "booking",
                "booking_id": bk_id,
                "unread_counts": {str(ObjectId()): 1},
                "last_message_at": now,
                "created_at": now,
                "updated_at": now,
            }
        )


def test_consolidated_bool_guards_requirement_roles_and_exports() -> None:
    import backend.app.schemas as schemas_pkg

    now, _, start, end = _times()
    u1 = ObjectId("67501a000000000000000100")
    u2 = ObjectId("67501a000000000000000105")
    bk_id = ObjectId("67501f000000000000000601")

    # 1. Conversation unread_counts must reject booleans before dict[str, int] coercion
    for bad_bool in (True, False):
        with pytest.raises(ValidationError):
            ConversationResponse.model_validate(
                {
                    "_id": ObjectId(),
                    "participant_ids": [u1, u2],
                    "context_type": "booking",
                    "booking_id": bk_id,
                    "unread_counts": {str(u1): bad_bool, str(u2): 0},
                    "last_message_at": now,
                    "created_at": now,
                    "updated_at": now,
                }
            )

    # 2. HelperApplication match_snapshot.suitability_label must reject booleans (Literal[0, 1])
    with pytest.raises(ValidationError):
        HelperApplicationResponse.model_validate(
            {
                "_id": ObjectId(),
                "requirement_id": ObjectId(),
                "requester_id": u1,
                "helper_id": u2,
                "helper_profile_id": ObjectId(),
                "initiator_type": "helper_applied",
                "status": "pending",
                "match_snapshot": {
                    "deterministic_skill_match": 1.0,
                    "distance_km": 2.0,
                    "suitability_label": True,
                },
                "created_at": now,
                "updated_at": now,
            }
        )

    # 3. HelperRequirementResponse supports optional parent_booking_id=None for p2h and checks roles
    req_base = {
        "_id": ObjectId(),
        "requester_id": u1,
        "title": "Need helpers for heavy shifting",
        "description": "Assist with shifting and staging site equipment.",
        "required_skill_key": "general_labour",
        "required_skill_label": "General Labour",
        "number_of_workers": 2,
        "filled_workers_count": 0,
        "task_complexity": "Low",
        "expected_duration_hours": 3.0,
        "urgency": "Normal",
        "material_required": False,
        "location": {"type": "Point", "coordinates": [80.25, 13.01]},
        "address": _address().model_dump(),
        "scheduled_start": start,
        "scheduled_end": end,
        "status": "open",
        "created_at": now,
        "updated_at": now,
    }
    p2h_without_parent = HelperRequirementResponse.model_validate(
        {
            **req_base,
            "workflow_type": "provider_to_helper",
            "requester_role": "provider",
            "parent_booking_id": None,
        }
    )
    assert p2h_without_parent.parent_booking_id is None

    with pytest.raises(ValidationError):
        HelperRequirementResponse.model_validate(
            {
                **req_base,
                "workflow_type": "provider_to_helper",
                "requester_role": "customer",
            }
        )

    with pytest.raises(ValidationError):
        HelperRequirementResponse.model_validate(
            {
                **req_base,
                "workflow_type": "customer_to_helper",
                "requester_role": "provider",
            }
        )

    # 4. Consolidated package __all__ exports smoke check
    assert schemas_pkg.__all__
    missing_exports = [name for name in schemas_pkg.__all__ if not hasattr(schemas_pkg, name)]
    assert missing_exports == []
    for expected_name in (
        "UserRegisterRequest",
        "ServiceProviderProfile",
        "HelperProfile",
        "ServiceRequest",
        "Booking",
        "HelperRequirement",
        "HelperApplication",
        "Review",
        "Notification",
        "Conversation",
        "Message",
    ):
        assert expected_name in schemas_pkg.__all__
