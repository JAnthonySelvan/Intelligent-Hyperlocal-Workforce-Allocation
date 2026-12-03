"""Argon2id password hashing and verification utilities."""

from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher, Type, extract_parameters
from argon2.exceptions import (
    Argon2Error,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from jwt import ExpiredSignatureError, InvalidTokenError

logger = logging.getLogger(__name__)

# Explicit OWASP-aligned Argon2id parameters matching argon2-cffi defaults
_ARGON2_TIME_COST = 3
_ARGON2_MEMORY_COST_KIB = 65536
_ARGON2_PARALLELISM = 4
_ARGON2_HASH_LENGTH = 32
_ARGON2_SALT_LENGTH = 16

_PASSWORD_HASHER = PasswordHasher(
    time_cost=_ARGON2_TIME_COST,
    memory_cost=_ARGON2_MEMORY_COST_KIB,
    parallelism=_ARGON2_PARALLELISM,
    hash_len=_ARGON2_HASH_LENGTH,
    salt_len=_ARGON2_SALT_LENGTH,
    type=Type.ID,
)


def _validate_non_empty_password(password: object, *, param_name: str) -> str:
    if not isinstance(password, str):
        raise TypeError(f"{param_name} must be a string.")
    if not password or not password.strip():
        raise ValueError(f"{param_name} cannot be empty or whitespace only.")
    return password


def hash_password(password: str) -> str:
    """Hash a non-empty password using Argon2id with a unique cryptographic salt."""
    validated = _validate_non_empty_password(password, param_name="password")
    try:
        return _PASSWORD_HASHER.hash(validated)
    except Argon2Error as exc:
        logger.error("Password hashing failed (%s).", type(exc).__name__)
        raise RuntimeError("Failed to hash password.") from exc


_MALFORMED_VERIFICATION_CUES: tuple[str, ...] = (
    "decoding",
    "encoding",
    "parameter",
    "incorrect",
)


def _is_malformed_hash_error(exc: VerificationError) -> bool:
    message = str(exc).lower()
    return any(cue in message for cue in _MALFORMED_VERIFICATION_CUES)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash.

    Returns ``False`` for password mismatches or malformed/non-Argon2id hashes,
    and raises ``RuntimeError`` if an unexpected Argon2 backend error occurs.
    """
    validated_password = _validate_non_empty_password(
        plain_password,
        param_name="plain_password",
    )
    if not isinstance(password_hash, str):
        raise TypeError("password_hash must be a string.")
    if not password_hash.startswith("$argon2id$"):
        return False

    try:
        params = extract_parameters(password_hash)
        if params.type != Type.ID:
            return False
        return bool(_PASSWORD_HASHER.verify(password_hash, validated_password))
    except VerifyMismatchError:
        return False
    except InvalidHashError as exc:
        logger.warning(
            "Stored password hash format invalid during verification (%s).",
            type(exc).__name__,
        )
        return False
    except VerificationError as exc:
        if _is_malformed_hash_error(exc):
            logger.warning(
                "Stored password hash could not be decoded during verification (%s).",
                type(exc).__name__,
            )
            return False
        logger.error(
            "Password verification failed due to Argon2 runtime error (%s).",
            type(exc).__name__,
        )
        raise RuntimeError("Password verification infrastructure error.") from exc
    except Argon2Error as exc:
        logger.error(
            "Password verification failed due to Argon2 runtime error (%s).",
            type(exc).__name__,
        )
        raise RuntimeError("Password verification infrastructure error.") from exc


class TokenConfigurationError(RuntimeError):
    """Raised when JWT signing or validation is invoked without a configured secret."""


class TokenError(RuntimeError):
    """Base error raised when an access token is invalid or expired."""


class TokenExpiredError(TokenError):
    """Raised when a JWT access token has passed its expiration timestamp."""


class TokenInvalidError(TokenError):
    """Raised when a JWT access token fails signature, algorithm, or claim checks."""


@dataclass(frozen=True)
class AuthenticatedTokenClaims:
    """Validated JWT access-token claims returned by ``decode_access_token``."""

    user_id: str
    role: str
    token_id: str
    issued_at: int
    expires_at: int


def _require_jwt_secret(secret_key: str | None) -> str:
    if not isinstance(secret_key, str) or len(secret_key.strip()) < 16:
        raise TokenConfigurationError(
            "JWT secret key must be configured via environment with at least 16 characters."
        )
    return secret_key.strip()


def create_access_token(
    *,
    user_id: str,
    role: str,
    secret_key: str | None,
    expires_minutes: int = 60,
    algorithm: str = "HS256",
) -> str:
    """Issue a signed HS256 JWT access token for an authenticated user."""
    validated_secret = _require_jwt_secret(secret_key)
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("user_id must be a non-empty string.")
    if not isinstance(role, str) or not role.strip():
        raise ValueError("role must be a non-empty string.")
    if expires_minutes < 1:
        raise ValueError("expires_minutes must be at least 1.")

    now = datetime.now(UTC)
    exp = now + timedelta(minutes=expires_minutes)
    payload = {
        "sub": user_id.strip(),
        "role": role.strip(),
        "type": "access",
        "jti": secrets.token_hex(12),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return str(jwt.encode(payload, validated_secret, algorithm=algorithm))


def decode_access_token(
    token: str,
    *,
    secret_key: str | None,
    algorithm: str = "HS256",
) -> AuthenticatedTokenClaims:
    """Validate and decode a signed JWT access token without leaking internals."""
    validated_secret = _require_jwt_secret(secret_key)
    if not isinstance(token, str) or not token.strip():
        raise TokenInvalidError("Access token must be a non-empty string.")

    try:
        payload = jwt.decode(
            token.strip(),
            validated_secret,
            algorithms=[algorithm],
            options={"require": ["sub", "role", "type", "jti", "iat", "exp"]},
        )
    except ExpiredSignatureError as exc:
        raise TokenExpiredError("Access token has expired.") from exc
    except InvalidTokenError as exc:
        raise TokenInvalidError("Invalid access token.") from exc

    if payload.get("type") != "access":
        raise TokenInvalidError("Invalid token type.")
    sub = payload.get("sub")
    role = payload.get("role")
    jti = payload.get("jti")
    iat = payload.get("iat")
    exp = payload.get("exp")
    if (
        not isinstance(sub, str)
        or not sub.strip()
        or not isinstance(role, str)
        or not role.strip()
        or not isinstance(jti, str)
        or not isinstance(iat, int)
        or not isinstance(exp, int)
    ):
        raise TokenInvalidError("Token claims are malformed.")

    return AuthenticatedTokenClaims(
        user_id=sub,
        role=role,
        token_id=jti,
        issued_at=iat,
        expires_at=exp,
    )
