"""Unit tests for Argon2id password hashing and verification utilities."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from argon2.exceptions import HashingError, VerificationError

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import backend.app.core as core_pkg
from backend.app.core.security import (
    TokenConfigurationError,
    TokenExpiredError,
    TokenInvalidError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_password_produces_unique_salted_argon2id_hashes() -> None:
    secret = "StrongDemoPass#2026"
    hash_1 = hash_password(secret)
    hash_2 = hash_password(secret)

    assert isinstance(hash_1, str) and len(hash_1) > 0
    assert isinstance(hash_2, str) and len(hash_2) > 0
    assert hash_1.startswith("$argon2id$")
    assert hash_2.startswith("$argon2id$")
    assert secret not in hash_1
    assert secret not in hash_2
    assert hash_1 != hash_2


def test_verify_password_succeeds_for_match_and_fails_for_mismatch() -> None:
    secret = "P@ssw0rd With Spaces!"
    stored_hash = hash_password(secret)

    assert verify_password(secret, stored_hash) is True
    assert verify_password("WrongPassword123", stored_hash) is False
    assert verify_password(secret.strip(), stored_hash) is True


@pytest.mark.parametrize(
    "bad_hash",
    [
        "",
        "   ",
        "not-a-valid-hash",
        "$argon2id$corrupted$payload",
        "$argon2id$v=19$m=65536,t=3,p=4$invalidbase64$invalidhash",
        "$2b$12$R9h/cIPz0gi.URNNX3kh2OPST9/PgBkqquzi.Ss7KIUgO2t0jWMUW",
        "$argon2i$v=19$m=65536,t=3,p=4$c29tZXNhbHQ$RdescudvJCsgt3ub+b+dWRWJTmaaJObG",
    ],
)
def test_malformed_or_unsupported_hashes_return_false_safely(
    bad_hash: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "ValidSecret#2026"
    with caplog.at_level("WARNING"):
        assert verify_password(secret, bad_hash) is False
    assert secret not in caplog.text
    if bad_hash.strip():
        assert bad_hash not in caplog.text


def test_corrupted_base64_in_valid_length_argon2id_hash_returns_false(
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "ValidSecret#2026"
    corrupted = hash_password(secret)[:-2] + "!!"
    with caplog.at_level("WARNING"):
        assert verify_password(secret, corrupted) is False
    assert secret not in caplog.text
    assert corrupted not in caplog.text


@pytest.mark.parametrize("bad_password", ["", "   ", "\t\n"])
def test_empty_or_whitespace_password_rejected(bad_password: str) -> None:
    valid_hash = hash_password("ValidSecret123")
    with pytest.raises(ValueError):
        hash_password(bad_password)
    with pytest.raises(ValueError):
        verify_password(bad_password, valid_hash)


@pytest.mark.parametrize("bad_type", [None, 12345, b"bytes-secret", ["secret"]])
def test_non_string_inputs_rejected(bad_type: object) -> None:
    valid_hash = hash_password("ValidSecret123")
    with pytest.raises(TypeError):
        hash_password(bad_type)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        verify_password(bad_type, valid_hash)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        verify_password("ValidSecret123", bad_type)  # type: ignore[arg-type]


def test_infrastructure_errors_never_succeed_silently_or_log_secrets(
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "TopSecret#999"
    valid_hash = hash_password(secret)

    failing_verify_hasher = MagicMock()
    failing_verify_hasher.verify.side_effect = VerificationError(
        "internal memory allocation failed"
    )
    with (
        patch("backend.app.core.security._PASSWORD_HASHER", failing_verify_hasher),
        caplog.at_level("ERROR"),
        pytest.raises(RuntimeError, match="infrastructure error"),
    ):
        verify_password(secret, valid_hash)

    failing_hash_hasher = MagicMock()
    failing_hash_hasher.hash.side_effect = HashingError("internal hashing failure")
    with (
        patch("backend.app.core.security._PASSWORD_HASHER", failing_hash_hasher),
        caplog.at_level("ERROR"),
        pytest.raises(RuntimeError, match="Failed to hash password"),
    ):
        hash_password(secret)

    assert secret not in caplog.text
    assert valid_hash not in caplog.text
    assert "hash_password" in core_pkg.__all__
    assert "verify_password" in core_pkg.__all__


def test_jwt_create_and_decode_roundtrip_and_failure_modes() -> None:
    import time

    secret = "test-jwt-secret-key-at-least-32-chars!"
    token = create_access_token(
        user_id="67502a000000000000000101",
        role="customer",
        secret_key=secret,
        expires_minutes=10,
    )
    claims = decode_access_token(token, secret_key=secret)
    assert claims.user_id == "67502a000000000000000101"
    assert claims.role == "customer"
    assert len(claims.token_id) > 0

    with pytest.raises(TokenInvalidError):
        decode_access_token(token, secret_key="wrong-secret-key-at-least-32-chars!")

    with pytest.raises(TokenInvalidError):
        decode_access_token("not.a.jwt", secret_key=secret)

    with pytest.raises(TokenConfigurationError):
        create_access_token(user_id="1", role="customer", secret_key=None)

    import jwt

    expired_token = jwt.encode(
        {
            "sub": "67502a000000000000000101",
            "role": "customer",
            "type": "access",
            "jti": "expired1",
            "iat": int(time.time()) - 120,
            "exp": int(time.time()) - 60,
        },
        secret,
        algorithm="HS256",
    )
    with pytest.raises(TokenExpiredError):
        decode_access_token(expired_token, secret_key=secret)
