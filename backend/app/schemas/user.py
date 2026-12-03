"""Pydantic v2 request and response schemas for MVP User domain models.

Note: ``EmailStr`` is intentionally avoided because ``email-validator`` is not
installed in ``backend/requirements.txt``; email validation follows the regex
and normalization rules defined in ``docs/BACKEND_STEP_3_MONGODB_SCHEMA_DESIGN.md``.
"""

from __future__ import annotations

import math
import re
from datetime import datetime
from typing import Annotated, Literal

from bson import ObjectId
from pydantic import (
    AliasChoices,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

# Grounded in docs/BACKEND_STEP_3_MONGODB_SCHEMA_DESIGN.md Section 3.1
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_E164_PHONE_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")

UserRole = Literal["customer", "provider", "helper", "admin"]
SelfRegistrationRole = Literal["customer", "provider", "helper"]
AccountStatus = Literal["active", "suspended", "deactivated", "deleted"]


def _coerce_object_id_str(value: object) -> str:
    """Convert a MongoDB ObjectId (or 24-hex string) to its string representation."""
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, str):
        cleaned = value.strip()
        if ObjectId.is_valid(cleaned):
            return str(ObjectId(cleaned))
    raise ValueError("Invalid MongoDB ObjectId.")


PyObjectIdStr = Annotated[str, BeforeValidator(_coerce_object_id_str)]


def _normalize_email(value: object) -> str:
    """Trim, lowercase, and validate basic email structure without external deps."""
    if not isinstance(value, str):
        raise ValueError("Email must be a string.")
    cleaned = value.strip().lower()
    if not cleaned or len(cleaned) > 254 or not _EMAIL_PATTERN.fullmatch(cleaned):
        raise ValueError("Invalid email address format.")
    local_part, domain_part = cleaned.split("@", 1)
    if (
        len(local_part) > 64
        or local_part.startswith(".")
        or local_part.endswith(".")
        or ".." in local_part
        or domain_part.startswith(".")
        or domain_part.endswith(".")
        or ".." in domain_part
    ):
        raise ValueError("Invalid email address format.")
    return cleaned


def _normalize_optional_phone(value: object) -> str | None:
    """Normalize optional E.164 phone numbers; blank strings collapse to None."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Phone must be a string.")
    compact = re.sub(r"[\s\-()]+", "", value.strip())
    if not compact:
        return None
    if not _E164_PHONE_PATTERN.fullmatch(compact):
        raise ValueError("Phone must use E.164 format (e.g., '+919876543210').")
    return compact


def _normalize_full_name(value: object) -> str:
    """Trim and collapse repeated whitespace in user full names."""
    if not isinstance(value, str):
        raise ValueError("Full name must be a string.")
    cleaned = " ".join(value.strip().split())
    if len(cleaned) < 2 or len(cleaned) > 100:
        raise ValueError("full_name must be between 2 and 100 characters.")
    return cleaned


def _normalize_optional_short_text(value: object, max_length: int) -> str | None:
    """Normalize optional location text strings, collapsing blanks to None."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Location field must be a string.")
    cleaned = " ".join(value.strip().split())
    if not cleaned:
        return None
    if len(cleaned) > max_length:
        raise ValueError(f"Value exceeds maximum length of {max_length} characters.")
    return cleaned


class UserLocation(BaseModel):
    """GeoJSON Point ([longitude, latitude]) and optional city/locality metadata."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["Point"] = "Point"
    coordinates: tuple[float, float]
    city: str | None = None
    locality: str | None = None
    postal_code: str | None = None

    @field_validator("coordinates", mode="before")
    @classmethod
    def reject_bool_coordinates(cls, coords: object) -> object:
        if isinstance(coords, (list, tuple)) and any(isinstance(coord, bool) for coord in coords):
            raise ValueError("Coordinates must not contain boolean values.")
        return coords

    @field_validator("coordinates")
    @classmethod
    def validate_coordinates(cls, coords: tuple[float, float]) -> tuple[float, float]:
        lon, lat = coords
        if not (math.isfinite(lon) and math.isfinite(lat)):
            raise ValueError("Coordinates must contain finite numbers.")
        if lon < -180.0 or lon > 180.0:
            raise ValueError("Longitude must be between -180.0 and 180.0.")
        if lat < -90.0 or lat > 90.0:
            raise ValueError("Latitude must be between -90.0 and 90.0.")
        return (lon, lat)

    @field_validator("city", "locality", mode="before")
    @classmethod
    def validate_area_text(cls, value: object) -> str | None:
        return _normalize_optional_short_text(value, max_length=100)

    @field_validator("postal_code", mode="before")
    @classmethod
    def validate_postal_code(cls, value: object) -> str | None:
        return _normalize_optional_short_text(value, max_length=20)


class UserRegisterRequest(BaseModel):
    """Request payload for registering an MVP user account."""

    model_config = ConfigDict(extra="forbid")

    role: SelfRegistrationRole
    full_name: str
    email: str
    password: str = Field(..., min_length=8, max_length=128)
    phone: str | None = None
    default_location: UserLocation | None = None

    @field_validator("full_name", mode="before")
    @classmethod
    def validate_full_name(cls, value: object) -> str:
        return _normalize_full_name(value)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value: object) -> str:
        return _normalize_email(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Password must not be empty or whitespace only.")
        return value

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value: object) -> str | None:
        return _normalize_optional_phone(value)


class UserLoginRequest(BaseModel):
    """Request payload for Email + Password authentication."""

    model_config = ConfigDict(extra="forbid")

    email: str
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value: object) -> str:
        return _normalize_email(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Password must not be empty or whitespace only.")
        return value


class UserUpdateRequest(BaseModel):
    """Request payload for updating client-mutable base user fields."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = None
    phone: str | None = None
    default_location: UserLocation | None = None

    @field_validator("full_name", mode="before")
    @classmethod
    def validate_full_name(cls, value: object) -> str | None:
        if value is None:
            return None
        return _normalize_full_name(value)

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value: object) -> str | None:
        return _normalize_optional_phone(value)

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "UserUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one updatable field must be provided.")
        if "full_name" in self.model_fields_set and self.full_name is None:
            raise ValueError("full_name cannot be set to null.")
        return self


class UserResponse(BaseModel):
    """Safe API response schema for User documents (excludes password/password_hash)."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: PyObjectIdStr = Field(validation_alias=AliasChoices("_id", "id"))
    role: UserRole
    full_name: str
    email: str
    phone: str | None = None
    email_verified: bool = False
    phone_verified: bool = False
    account_status: AccountStatus = "active"
    default_location: UserLocation | None = None
    profile_completed: bool
    last_login_at: datetime | None = None
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("full_name", mode="before")
    @classmethod
    def validate_full_name(cls, value: object) -> str:
        return _normalize_full_name(value)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value: object) -> str:
        return _normalize_email(value)

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value: object) -> str | None:
        return _normalize_optional_phone(value)
