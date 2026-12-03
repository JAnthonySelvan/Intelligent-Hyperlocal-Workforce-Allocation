"""FastAPI HTTP endpoints for registration, login, logout, and active session."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from ...core.config import Settings, get_cached_settings
from ...schemas.auth import (
    AuthLoginRequest,
    AuthLogoutResponse,
    AuthRegisterRequest,
    AuthSessionResponse,
)
from ...schemas.user import UserResponse
from ...services.auth_service import (
    AccountStatusError,
    AuthConfigurationError,
    AuthDatabaseError,
    AuthService,
    AuthServiceError,
    AuthValidationError,
    DuplicateAccountError,
    ForbiddenRoleError,
    InvalidCredentialsError,
)
from ..dependencies.auth import extract_access_token, get_auth_service, get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_auth_cookie(response: Response, *, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
        secure=settings.is_auth_cookie_secure,
        max_age=settings.jwt_access_token_expire_minutes * 60,
        path="/",
    )


def _clear_auth_cookie(response: Response, *, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.auth_cookie_name,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
        secure=settings.is_auth_cookie_secure,
        path="/",
    )


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a Customer, Service Provider, or Helper account",
)
async def register_account(
    payload: AuthRegisterRequest,
    response: Response,
    settings: Annotated[Settings, Depends(get_cached_settings)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthSessionResponse:
    """Create a MongoDB user (and worker profile when applicable) and set an HttpOnly JWT cookie."""
    try:
        session, token = await auth_service.register_user(
            payload, auth_scheme="httponly_cookie"
        )
    except ForbiddenRoleError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except DuplicateAccountError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except AuthValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except (AuthConfigurationError, AuthDatabaseError, AuthServiceError) as exc:
        logger.error("Registration failed (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to complete registration due to an internal error.",
        ) from exc

    _set_auth_cookie(response, token=token, settings=settings)
    return session


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate with email and password",
)
async def login_account(
    payload: AuthLoginRequest,
    response: Response,
    settings: Annotated[Settings, Depends(get_cached_settings)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthSessionResponse:
    """Verify credentials using Argon2id and issue a signed HttpOnly JWT session cookie."""
    try:
        session, token = await auth_service.login_user(
            payload, auth_scheme="httponly_cookie"
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except AccountStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except (AuthConfigurationError, AuthDatabaseError, AuthServiceError) as exc:
        logger.error("Login failed (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to complete login due to an internal error.",
        ) from exc

    _set_auth_cookie(response, token=token, settings=settings)
    return session


@router.post(
    "/logout",
    response_model=AuthLogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Sign out and clear the session cookie",
)
async def logout_account(
    response: Response,
    settings: Annotated[Settings, Depends(get_cached_settings)],
) -> AuthLogoutResponse:
    """Clear the HttpOnly authentication cookie safely."""
    _clear_auth_cookie(response, settings=settings)
    return AuthLogoutResponse()


@router.get(
    "/me",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Fetch the currently authenticated user and role profile",
)
async def read_current_session(
    request: Request,
    current_user: Annotated[UserResponse, Depends(get_current_user)],
    settings: Annotated[Settings, Depends(get_cached_settings)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthSessionResponse:
    """Return active authenticated user session without exposing tokens or password hashes."""
    _token, scheme = extract_access_token(request, settings)
    scheme_value = "bearer" if scheme == "bearer" else "httponly_cookie"
    try:
        return await auth_service.get_session_for_user(
            current_user, auth_scheme=scheme_value
        )
    except (AuthDatabaseError, AuthServiceError) as exc:
        logger.error("Session profile fetch failed (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to load current user profile.",
        ) from exc
