"""Argon2id password hashing and verification utilities."""

from __future__ import annotations

import logging

from argon2 import PasswordHasher, Type, extract_parameters
from argon2.exceptions import (
    Argon2Error,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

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
