"""Unit tests for MVP User Pydantic v2 schemas."""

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

from backend.app.schemas.user import (
    UserLocation,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
    UserUpdateRequest,
)


def test_valid_customer_provider_and_helper_registration() -> None:
    customer = UserRegisterRequest(
        role="customer",
        full_name="  Aarav   Mehta ",
        email="  Aarav.Mehta@Example.COM ",
        password="StrongPassword123",
    )
    assert customer.role == "customer"
    assert customer.full_name == "Aarav Mehta"
    assert customer.email == "aarav.mehta@example.com"
    assert customer.phone is None
    assert customer.default_location is None

    provider = UserRegisterRequest(
        role="provider",
        full_name="Karthik Subramanian",
        email="karthik.elec@example.invalid",
        password="ProviderPass!99",
        default_location=UserLocation(
            coordinates=(80.2707, 13.0827),
            city="Chennai",
            locality="Adyar",
            postal_code="600020",
        ),
    )
    assert provider.role == "provider"
    assert provider.default_location is not None
    assert provider.default_location.type == "Point"
    assert provider.default_location.coordinates == (80.2707, 13.0827)

    helper = UserRegisterRequest(
        role="helper",
        full_name="Suresh Kumar",
        email="suresh.helper@example.invalid",
        password="HelperPass!99",
        phone="+91 98765-43210",
    )
    assert helper.role == "helper"
    assert helper.phone == "+919876543210"


@pytest.mark.parametrize("bad_role", ["manager", "worker", "superadmin", "admin", ""])
def test_invalid_registration_role_rejected(bad_role: str) -> None:
    with pytest.raises(ValidationError):
        UserRegisterRequest(
            role=bad_role,  # type: ignore[arg-type]
            full_name="Test User",
            email="test@example.com",
            password="StrongPassword123",
        )


@pytest.mark.parametrize(
    "bad_email",
    [
        "not-an-email",
        "user@",
        "@example.com",
        "user@localhost",
        "bad..dots@example.com",
        "user@example..com",
        "   ",
    ],
)
def test_invalid_email_rejected(bad_email: str) -> None:
    with pytest.raises(ValidationError):
        UserRegisterRequest(
            role="customer",
            full_name="Test User",
            email=bad_email,
            password="StrongPassword123",
        )

    with pytest.raises(ValidationError):
        UserLoginRequest(email=bad_email, password="StrongPassword123")


def test_missing_required_email_and_missing_password_rejected() -> None:
    with pytest.raises(ValidationError):
        UserRegisterRequest(
            role="customer",
            full_name="Test User",
            password="StrongPassword123",
        )  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        UserRegisterRequest(
            role="customer",
            full_name="Test User",
            email="user@example.com",
        )  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        UserRegisterRequest(
            role="customer",
            full_name="Test User",
            email="user@example.com",
            password="short",
        )

    with pytest.raises(ValidationError):
        UserRegisterRequest(
            role="customer",
            full_name="Test User",
            email="user@example.com",
            password="        ",
        )

    with pytest.raises(ValidationError):
        UserLoginRequest(email="user@example.com")  # type: ignore[call-arg]


def test_optional_phone_normalization_and_validation() -> None:
    blank_phone = UserRegisterRequest(
        role="customer",
        full_name="Blank Phone",
        email="blank.phone@example.com",
        password="StrongPassword123",
        phone="   ",
    )
    assert blank_phone.phone is None

    with pytest.raises(ValidationError):
        UserRegisterRequest(
            role="customer",
            full_name="Bad Phone",
            email="bad.phone@example.com",
            password="StrongPassword123",
            phone="9876543210",  # missing leading '+' country code for E.164
        )


def test_user_response_converts_objectid_and_excludes_password() -> None:
    now = datetime(2026, 12, 3, 10, 15, tzinfo=timezone.utc)
    oid = ObjectId("67501a000000000000000101")
    db_doc = {
        "_id": oid,
        "role": "admin",
        "full_name": "Platform Admin",
        "email": "Admin@Example.com",
        "phone": None,
        "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$fake$hash",
        "password": "should-never-serialize",
        "email_verified": True,
        "phone_verified": False,
        "account_status": "active",
        "default_location": {
            "type": "Point",
            "coordinates": [80.2707, 13.0827],
            "city": "Chennai",
        },
        "profile_completed": True,
        "last_login_at": now,
        "deleted_at": None,
        "created_at": now,
        "updated_at": now,
    }

    resp = UserResponse.model_validate(db_doc)
    assert resp.id == "67501a000000000000000101"
    assert isinstance(resp.id, str)
    assert resp.email == "admin@example.com"
    assert resp.role == "admin"

    dumped = resp.model_dump()
    json_payload = json.loads(resp.model_dump_json())
    for payload in (dumped, json_payload):
        assert payload["id"] == "67501a000000000000000101"
        assert "_id" not in payload
        assert "password" not in payload
        assert "password_hash" not in payload

    with pytest.raises(ValidationError):
        UserResponse.model_validate({**db_doc, "_id": "not-a-valid-objectid"})


def test_user_login_and_profile_update_validation() -> None:
    login = UserLoginRequest(email=" USER@Example.COM ", password="my-password")
    assert login.email == "user@example.com"
    assert login.password == "my-password"

    update = UserUpdateRequest(full_name="  Updated   Name ", phone="+91 9876543210")
    assert update.full_name == "Updated Name"
    assert update.phone == "+919876543210"

    # Reject empty update payloads and immutable role/email injection attempts
    with pytest.raises(ValidationError):
        UserUpdateRequest()

    with pytest.raises(ValidationError):
        UserUpdateRequest(full_name=None)

    with pytest.raises(ValidationError):
        UserUpdateRequest(role="admin")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        UserUpdateRequest(email="new@example.com")  # type: ignore[call-arg]

    # GeoJSON [longitude, latitude] bounds check and boolean rejection
    with pytest.raises(ValidationError):
        UserLocation(coordinates=(13.0, 95.0))

    with pytest.raises(ValidationError):
        UserLocation(coordinates=(True, False))  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        UserLocation(coordinates=(80.25, False))  # type: ignore[arg-type]
