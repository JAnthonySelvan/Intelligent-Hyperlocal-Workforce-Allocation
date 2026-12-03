"""FastAPI JWT authentication and role-based authorization dependencies."""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status

from ...core.config import Settings, get_cached_settings
from ...db.connection import get_database
from ...repositories.helper_profile_repository import HelperProfileRepository
from ...repositories.service_category_repository import ServiceCategoryRepository
from ...repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from ...repositories.user_repository import UserRepository
from ...schemas.user import UserResponse, UserRole
from ...services.auth_service import (
    AccountStatusError,
    AuthConfigurationError,
    AuthDatabaseError,
    AuthService,
    InvalidCredentialsError,
)


def get_auth_service(
    database: Annotated[Any, Depends(get_database)],
    settings: Annotated[Settings, Depends(get_cached_settings)],
) -> AuthService:
    """Construct ``AuthService`` using request-scoped MongoDB repositories."""
    return AuthService(
        user_repository=UserRepository(database),
        service_provider_profile_repository=ServiceProviderProfileRepository(database),
        helper_profile_repository=HelperProfileRepository(database),
        service_category_repository=ServiceCategoryRepository(database),
        settings=settings,
    )


def extract_access_token(
    request: Request,
    settings: Settings,
) -> tuple[str | None, str]:
    """Extract access token from ``Authorization: Bearer`` header or HttpOnly cookie."""
    auth_header = request.headers.get("Authorization")
    if auth_header:
        parts = auth_header.strip().split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Authorization header format.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return parts[1].strip(), "bearer"

    cookie_token = request.cookies.get(settings.auth_cookie_name)
    if cookie_token and cookie_token.strip():
        return cookie_token.strip(), "httponly_cookie"
    return None, "httponly_cookie"


async def get_current_user(
    request: Request,
    settings: Annotated[Settings, Depends(get_cached_settings)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    """Resolve and validate the currently authenticated active user."""
    token, _scheme = extract_access_token(request, settings)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return await auth_service.resolve_user_from_token(token)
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
    except AuthConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except AuthDatabaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify user session.",
        ) from exc


def require_roles(
    *allowed_roles: UserRole,
) -> Callable[..., Coroutine[Any, Any, UserResponse]]:
    """Create a FastAPI dependency enforcing authenticated role membership."""
    allowed_set = frozenset(allowed_roles)

    async def _role_guard(
        current_user: Annotated[UserResponse, Depends(get_current_user)],
    ) -> UserResponse:
        if current_user.role not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Access restricted to roles: {', '.join(sorted(allowed_set))}."
                ),
            )
        return current_user

    return _role_guard


require_customer = require_roles("customer")
require_provider = require_roles("provider")
require_helper = require_roles("helper")
require_admin = require_roles("admin")
