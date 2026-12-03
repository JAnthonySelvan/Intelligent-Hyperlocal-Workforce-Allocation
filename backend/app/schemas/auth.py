"""Pydantic v2 authentication request and response contracts."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .helper_profile import HelperProfileCreateRequest, HelperProfileResponse
from .service_provider_profile import (
    ServiceProviderProfileCreateRequest,
    ServiceProviderProfileResponse,
)
from .user import (
    SelfRegistrationRole,
    UserLocation,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)

_HAS_LETTER = re.compile(r"[A-Za-z]")
_HAS_DIGIT = re.compile(r"\d")


class AuthRegisterRequest(BaseModel):
    """Unified public registration request for Customer, Service Provider, or Helper."""

    model_config = ConfigDict(extra="forbid")

    role: SelfRegistrationRole
    full_name: str
    email: str
    password: str = Field(..., min_length=8, max_length=128)
    phone: str | None = None
    default_location: UserLocation | None = None
    provider_profile: ServiceProviderProfileCreateRequest | None = None
    helper_profile: HelperProfileCreateRequest | None = None

    @field_validator("full_name", mode="before")
    @classmethod
    def validate_full_name(cls, value: object) -> str:
        return UserRegisterRequest.validate_full_name(value)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value: object) -> str:
        return UserRegisterRequest.validate_email(value)

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value: object) -> str | None:
        return UserRegisterRequest.validate_phone(value)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Password cannot be empty or whitespace only.")
        if value != value.strip():
            raise ValueError("Password cannot start or end with whitespace.")
        if not _HAS_LETTER.search(value) or not _HAS_DIGIT.search(value):
            raise ValueError(
                "Password must be at least 8 characters and include both letters and numbers."
            )
        return value

    @model_validator(mode="after")
    def validate_role_specific_profiles(self) -> "AuthRegisterRequest":
        if self.role == "customer":
            if self.provider_profile is not None or self.helper_profile is not None:
                raise ValueError(
                    "Customer registration cannot include provider_profile or helper_profile."
                )
        elif self.role == "provider":
            if self.provider_profile is None:
                raise ValueError("provider_profile is required when registering as a provider.")
            if self.helper_profile is not None:
                raise ValueError("Provider registration cannot include helper_profile.")
        elif self.role == "helper":
            if self.helper_profile is None:
                raise ValueError("helper_profile is required when registering as a helper.")
            if self.provider_profile is not None:
                raise ValueError("Helper registration cannot include provider_profile.")
        return self


class AuthLoginRequest(UserLoginRequest):
    """Email + Password login payload."""


class AuthSessionResponse(BaseModel):
    """Safe authenticated session response (never exposes tokens or password hashes)."""

    model_config = ConfigDict(extra="forbid")

    authenticated: Literal[True] = True
    auth_scheme: Literal["httponly_cookie", "bearer"] = "httponly_cookie"
    user: UserResponse
    provider_profile: ServiceProviderProfileResponse | None = None
    helper_profile: HelperProfileResponse | None = None


class AuthLogoutResponse(BaseModel):
    """Safe logout response after clearing session credentials."""

    model_config = ConfigDict(extra="forbid")

    authenticated: Literal[False] = False
    message: str = "Signed out successfully."
