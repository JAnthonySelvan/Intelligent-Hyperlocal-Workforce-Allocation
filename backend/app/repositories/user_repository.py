"""Asynchronous repository for ``users`` persistence and safe queries."""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pymongo import DESCENDING

from ..schemas.user import (
    AccountStatus,
    PyObjectIdStr,
    UserLocation,
    UserRegisterRequest,
    UserResponse,
    UserRole,
    UserUpdateRequest,
)
from .base import BaseRepository, to_object_id, utc_now

_USER_SAFE_PROJECTION: dict[str, int] = {"password_hash": 0, "password": 0}


def normalize_email_lookup(email: str) -> str:
    """Normalize an email address consistently for unique-index lookup."""
    if not isinstance(email, str):
        raise ValueError("email must be a string.")
    cleaned = email.strip().lower()
    if not cleaned:
        raise ValueError("email cannot be empty.")
    return cleaned


class UserCreateRecord(BaseModel):
    """Typed persistence payload for inserting a new user with an already-hashed password."""

    model_config = ConfigDict(extra="forbid")

    role: UserRole
    full_name: str
    email: str
    password_hash: str = Field(..., min_length=1)
    phone: str | None = None
    default_location: UserLocation | None = None
    email_verified: bool = False
    phone_verified: bool = False
    profile_completed: bool | None = None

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

    @field_validator("password_hash")
    @classmethod
    def validate_password_hash(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("password_hash cannot be empty or whitespace only.")
        return value


def _to_safe_user_response(doc: dict[str, Any]) -> UserResponse:
    sanitized = {k: v for k, v in doc.items() if k not in {"password_hash", "password"}}
    return UserResponse.model_validate(sanitized)


class UserRepository(BaseRepository):
    """Async data access repository for the ``users`` collection."""

    def __init__(self, database: Any) -> None:
        super().__init__(database, "users")

    async def create_user(
        self,
        payload: UserCreateRecord,
        *,
        session: Any | None = None,
    ) -> UserResponse:
        """Insert a new user document and return a safe ``UserResponse`` without ``password_hash``."""
        now = utc_now()
        profile_completed = (
            payload.profile_completed
            if payload.profile_completed is not None
            else payload.role in {"customer", "admin"}
        )
        doc: dict[str, Any] = {
            "role": payload.role,
            "full_name": payload.full_name,
            "email": payload.email,
            "phone": payload.phone,
            "password_hash": payload.password_hash,
            "email_verified": payload.email_verified,
            "phone_verified": payload.phone_verified,
            "account_status": "active",
            "default_location": (
                payload.default_location.model_dump() if payload.default_location is not None else None
            ),
            "profile_completed": profile_completed,
            "last_login_at": None,
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        }
        inserted_id = await self._insert_one(doc, session=session)
        doc["_id"] = inserted_id
        return _to_safe_user_response(doc)

    async def find_by_id(
        self,
        user_id: PyObjectIdStr | ObjectId,
        *,
        include_deleted: bool = False,
        session: Any | None = None,
    ) -> UserResponse | None:
        """Fetch a user by ObjectId without exposing ``password_hash``."""
        oid = to_object_id(user_id, field_name="user_id")
        query: dict[str, Any] = {"_id": oid}
        if not include_deleted:
            query["account_status"] = {"$ne": "deleted"}
        doc = await self._find_one(query, projection=_USER_SAFE_PROJECTION, session=session)
        return _to_safe_user_response(doc) if doc is not None else None

    async def find_by_email(
        self,
        email: str,
        *,
        include_deleted: bool = False,
        session: Any | None = None,
    ) -> UserResponse | None:
        """Fetch a user by normalized lowercase email without exposing ``password_hash``."""
        normalized_email = normalize_email_lookup(email)
        query: dict[str, Any] = {"email": normalized_email}
        if not include_deleted:
            query["account_status"] = {"$ne": "deleted"}
        doc = await self._find_one(query, projection=_USER_SAFE_PROJECTION, session=session)
        return _to_safe_user_response(doc) if doc is not None else None

    async def update_user(
        self,
        user_id: PyObjectIdStr | ObjectId,
        update: UserUpdateRequest,
        *,
        session: Any | None = None,
    ) -> UserResponse | None:
        """Update permitted client-mutable profile fields on an active/non-deleted user."""
        oid = to_object_id(user_id, field_name="user_id")
        updates = update.model_dump(exclude_unset=True)
        updates["updated_at"] = utc_now()
        doc = await self._find_one_and_update(
            {"_id": oid, "account_status": {"$ne": "deleted"}},
            {"$set": updates},
            projection=_USER_SAFE_PROJECTION,
            session=session,
        )
        return _to_safe_user_response(doc) if doc is not None else None

    async def email_exists(
        self,
        email: str,
        *,
        session: Any | None = None,
    ) -> bool:
        """Check global email reservation across all accounts including soft-deleted ones (OPEN-1)."""
        normalized_email = normalize_email_lookup(email)
        doc = await self._find_one(
            {"email": normalized_email},
            projection={"_id": 1},
            session=session,
        )
        return doc is not None

    async def find_auth_user_by_email(
        self,
        email: str,
        *,
        session: Any | None = None,
    ) -> tuple[UserResponse, str] | None:
        """Fetch user metadata and stored ``password_hash`` strictly for login verification."""
        normalized_email = normalize_email_lookup(email)
        doc = await self._find_one({"email": normalized_email}, session=session)
        if doc is None:
            return None
        password_hash = doc.get("password_hash")
        if not isinstance(password_hash, str) or not password_hash:
            return None
        return _to_safe_user_response(doc), password_hash

    async def record_last_login(
        self,
        user_id: PyObjectIdStr | ObjectId,
        *,
        session: Any | None = None,
    ) -> UserResponse | None:
        """Update ``last_login_at`` for an active non-deleted account."""
        oid = to_object_id(user_id, field_name="user_id")
        now = utc_now()
        doc = await self._find_one_and_update(
            {"_id": oid, "account_status": {"$ne": "deleted"}},
            {"$set": {"last_login_at": now, "updated_at": now}},
            projection=_USER_SAFE_PROJECTION,
            session=session,
        )
        return _to_safe_user_response(doc) if doc is not None else None

    async def delete_by_id(
        self,
        user_id: PyObjectIdStr | ObjectId,
        *,
        session: Any | None = None,
    ) -> bool:
        """Hard-delete a newly created user only for atomic registration rollback."""
        oid = to_object_id(user_id, field_name="user_id")
        deleted_count = await self._delete_one({"_id": oid}, session=session)
        return deleted_count == 1

    async def count_matching(
        self,
        *,
        role: UserRole | None = None,
        account_status: AccountStatus | None = None,
        exclude_deleted: bool = True,
        session: Any | None = None,
    ) -> int:
        """Count users filtered optionally by role and account status."""
        query: dict[str, Any] = {}
        if role is not None:
            query["role"] = role
        if account_status is not None:
            query["account_status"] = account_status
        elif exclude_deleted:
            query["account_status"] = {"$ne": "deleted"}
        return await self._count_documents(query, session=session)

    async def list_users(
        self,
        *,
        role: UserRole | None = None,
        account_status: AccountStatus | None = None,
        limit: int = 100,
        session: Any | None = None,
    ) -> list[UserResponse]:
        """List safe user accounts (excluding sensitive credential fields) for admin views."""
        query: dict[str, Any] = {"account_status": {"$ne": "deleted"}}
        if role is not None:
            query["role"] = role
        if account_status is not None:
            query["account_status"] = account_status
        docs = await self._find_many(
            query,
            projection=_USER_SAFE_PROJECTION,
            sort=[("created_at", DESCENDING)],
            limit=limit,
            session=session,
        )
        return [_to_safe_user_response(doc) for doc in docs]

    async def update_account_status(
        self,
        user_id: PyObjectIdStr | ObjectId,
        *,
        account_status: AccountStatus,
        session: Any | None = None,
    ) -> UserResponse | None:
        """Update account lifecycle status on a non-deleted user."""
        oid = to_object_id(user_id, field_name="user_id")
        doc = await self._find_one_and_update(
            {"_id": oid, "account_status": {"$ne": "deleted"}},
            {"$set": {"account_status": account_status, "updated_at": utc_now()}},
            projection=_USER_SAFE_PROJECTION,
            session=session,
        )
        return _to_safe_user_response(doc) if doc is not None else None
