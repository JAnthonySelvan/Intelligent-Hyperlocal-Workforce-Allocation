"""Authentication, registration, and session resolution service."""

from __future__ import annotations

import logging
from typing import Literal

from ..core.config import Settings
from ..core.security import (
    TokenConfigurationError,
    TokenExpiredError,
    TokenInvalidError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from ..repositories.base import DuplicateKeyRepositoryError, InvalidIdentifierError, RepositoryError
from ..repositories.helper_profile_repository import HelperProfileRepository
from ..repositories.service_category_repository import ServiceCategoryRepository
from ..repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ..repositories.user_repository import UserCreateRecord, UserRepository
from ..schemas.auth import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthSessionResponse,
)
from ..schemas.helper_profile import HelperProfileResponse
from ..schemas.service_provider_profile import ServiceProviderProfileResponse
from ..schemas.user import UserResponse

logger = logging.getLogger(__name__)


class AuthServiceError(RuntimeError):
    """Base error raised for authentication service failures."""


class AuthValidationError(AuthServiceError, ValueError):
    """Raised when registration taxonomy or account constraints fail."""


class DuplicateAccountError(AuthServiceError):
    """Raised when registration conflicts with an existing email or phone."""


class InvalidCredentialsError(AuthServiceError):
    """Raised when login credentials or bearer/cookie tokens are invalid or expired."""


class AccountStatusError(AuthServiceError):
    """Raised when an account is suspended, deactivated, or soft-deleted."""


class ForbiddenRoleError(AuthServiceError):
    """Raised when an unauthorized role such as admin is requested publicly."""


class AuthConfigurationError(AuthServiceError):
    """Raised when JWT signing secrets are missing or misconfigured."""


class AuthDatabaseError(AuthServiceError):
    """Raised when a MongoDB repository operation fails during auth."""


class AuthService:
    """Coordinates Argon2id password verification, user/profile creation, and JWT sessions."""

    def __init__(
        self,
        *,
        user_repository: UserRepository,
        service_provider_profile_repository: ServiceProviderProfileRepository,
        helper_profile_repository: HelperProfileRepository,
        service_category_repository: ServiceCategoryRepository,
        settings: Settings,
    ) -> None:
        self._users = user_repository
        self._provider_profiles = service_provider_profile_repository
        self._helper_profiles = helper_profile_repository
        self._categories = service_category_repository
        self._settings = settings

    @staticmethod
    def _ensure_account_active(user: UserResponse) -> None:
        if user.deleted_at is not None or user.account_status == "deleted":
            raise AccountStatusError("This account has been deleted.")
        if user.account_status != "active":
            raise AccountStatusError(
                f"Account access denied because status is '{user.account_status}'."
            )

    def _issue_user_token(self, user: UserResponse) -> str:
        try:
            return create_access_token(
                user_id=user.id,
                role=user.role,
                secret_key=self._settings.jwt_secret_key,
                expires_minutes=self._settings.jwt_access_token_expire_minutes,
                algorithm=self._settings.jwt_algorithm,
            )
        except TokenConfigurationError as exc:
            logger.error("Authentication token signing misconfigured.")
            raise AuthConfigurationError(
                "Authentication service is not configured."
            ) from exc

    async def _load_role_profiles(
        self,
        user: UserResponse,
    ) -> tuple[ServiceProviderProfileResponse | None, HelperProfileResponse | None]:
        try:
            if user.role == "provider":
                return await self._provider_profiles.find_by_user_id(user.id), None
            if user.role == "helper":
                return None, await self._helper_profiles.find_by_user_id(user.id)
            return None, None
        except RepositoryError as exc:
            logger.error("Failed to load worker profile (%s).", type(exc).__name__)
            raise AuthDatabaseError("Failed to load user profile data.") from exc

    async def _validate_provider_categories_exist(self, category_keys: list[str]) -> None:
        for category_key in category_keys:
            cat = await self._categories.find_by_canonical_key(category_key, active_only=True)
            if cat is None or cat.worker_type != "service_provider":
                raise AuthValidationError(
                    f"Service category '{category_key}' is not active or not supported for providers."
                )

    async def register_user(
        self,
        payload: AuthRegisterRequest,
        *,
        auth_scheme: Literal["httponly_cookie", "bearer"] = "httponly_cookie",
    ) -> tuple[AuthSessionResponse, str]:
        """Register Customer, Service Provider, or Helper with Argon2id hashing and JWT."""
        if payload.role not in {"customer", "provider", "helper"}:
            raise ForbiddenRoleError("Public registration only supports customer, provider, or helper.")

        try:
            if await self._users.email_exists(payload.email):
                raise DuplicateAccountError("An account with this email already exists.")
            if payload.role == "provider" and payload.provider_profile is not None:
                await self._validate_provider_categories_exist(
                    list(payload.provider_profile.category_keys)
                )
        except (DuplicateAccountError, AuthValidationError):
            raise
        except RepositoryError as exc:
            logger.error("Registration pre-check failed (%s).", type(exc).__name__)
            raise AuthDatabaseError("Failed to validate account availability.") from exc

        password_hash = hash_password(payload.password)
        user_record = UserCreateRecord(
            role=payload.role,
            full_name=payload.full_name,
            email=payload.email,
            password_hash=password_hash,
            phone=payload.phone,
            default_location=payload.default_location,
            profile_completed=True,
        )

        try:
            created_user = await self._users.create_user(user_record)
        except DuplicateKeyRepositoryError as exc:
            raise DuplicateAccountError(
                "An account with this email or phone number already exists."
            ) from exc
        except RepositoryError as exc:
            logger.error("User creation failed (%s).", type(exc).__name__)
            raise AuthDatabaseError("Failed to create user account.") from exc

        provider_profile: ServiceProviderProfileResponse | None = None
        helper_profile: HelperProfileResponse | None = None

        try:
            if payload.role == "provider" and payload.provider_profile is not None:
                provider_profile = await self._provider_profiles.create_profile(
                    created_user.id,
                    payload.provider_profile,
                    verification_status="pending",
                )
            elif payload.role == "helper" and payload.helper_profile is not None:
                helper_profile = await self._helper_profiles.create_profile(
                    created_user.id,
                    payload.helper_profile,
                    verification_status="pending",
                )
        except DuplicateKeyRepositoryError as exc:
            await self._rollback_created_user(created_user.id)
            raise DuplicateAccountError("A profile for this user already exists.") from exc
        except RepositoryError as exc:
            await self._rollback_created_user(created_user.id)
            logger.error("Role profile creation failed (%s).", type(exc).__name__)
            raise AuthDatabaseError("Failed to create worker onboarding profile.") from exc

        token = self._issue_user_token(created_user)
        session = AuthSessionResponse(
            auth_scheme=auth_scheme,
            user=created_user,
            provider_profile=provider_profile,
            helper_profile=helper_profile,
        )
        return session, token

    async def _rollback_created_user(self, user_id: str) -> None:
        try:
            await self._users.delete_by_id(user_id)
        except RepositoryError as rollback_exc:
            logger.error(
                "Failed compensating delete for incomplete registration (%s).",
                type(rollback_exc).__name__,
            )

    async def login_user(
        self,
        payload: AuthLoginRequest,
        *,
        auth_scheme: Literal["httponly_cookie", "bearer"] = "httponly_cookie",
    ) -> tuple[AuthSessionResponse, str]:
        """Verify email + Argon2id password, validate status, and mint a JWT session."""
        try:
            auth_match = await self._users.find_auth_user_by_email(payload.email)
        except RepositoryError as exc:
            logger.error("Login lookup failed (%s).", type(exc).__name__)
            raise AuthDatabaseError("Authentication failed due to a database error.") from exc

        if auth_match is None:
            raise InvalidCredentialsError("Invalid email or password.")

        user, stored_hash = auth_match
        try:
            password_ok = verify_password(payload.password, stored_hash)
        except (TypeError, ValueError, RuntimeError) as exc:
            logger.error("Password verification error (%s).", type(exc).__name__)
            raise InvalidCredentialsError("Invalid email or password.") from exc

        if not password_ok:
            raise InvalidCredentialsError("Invalid email or password.")

        self._ensure_account_active(user)

        try:
            updated_user = await self._users.record_last_login(user.id)
            if updated_user is not None:
                user = updated_user
        except RepositoryError as exc:
            logger.warning("Non-fatal error updating last_login_at (%s).", type(exc).__name__)

        provider_profile, helper_profile = await self._load_role_profiles(user)
        token = self._issue_user_token(user)
        return (
            AuthSessionResponse(
                auth_scheme=auth_scheme,
                user=user,
                provider_profile=provider_profile,
                helper_profile=helper_profile,
            ),
            token,
        )

    async def resolve_user_from_token(self, token: str) -> UserResponse:
        """Decode JWT token and return the active user record from MongoDB."""
        try:
            claims = decode_access_token(
                token,
                secret_key=self._settings.jwt_secret_key,
                algorithm=self._settings.jwt_algorithm,
            )
        except TokenConfigurationError as exc:
            logger.error("Token verification misconfigured.")
            raise AuthConfigurationError("Authentication service is not configured.") from exc
        except TokenExpiredError as exc:
            raise InvalidCredentialsError("Authentication token has expired.") from exc
        except TokenInvalidError as exc:
            raise InvalidCredentialsError("Invalid authentication token.") from exc

        try:
            user = await self._users.find_by_id(claims.user_id, include_deleted=True)
        except InvalidIdentifierError as exc:
            raise InvalidCredentialsError("Invalid authentication token subject.") from exc
        except RepositoryError as exc:
            logger.error("Database failure resolving current user (%s).", type(exc).__name__)
            raise AuthDatabaseError("Failed to validate authenticated user session.") from exc

        if user is None:
            raise InvalidCredentialsError("Authenticated user account was not found.")

        self._ensure_account_active(user)
        if user.role != claims.role:
            raise InvalidCredentialsError("Authentication token role claim is stale or invalid.")
        return user

    async def get_session_for_user(
        self,
        user: UserResponse,
        *,
        auth_scheme: Literal["httponly_cookie", "bearer"] = "httponly_cookie",
    ) -> AuthSessionResponse:
        """Build full session summary including worker profile when applicable."""
        provider_profile, helper_profile = await self._load_role_profiles(user)
        return AuthSessionResponse(
            auth_scheme=auth_scheme,
            user=user,
            provider_profile=provider_profile,
            helper_profile=helper_profile,
        )
