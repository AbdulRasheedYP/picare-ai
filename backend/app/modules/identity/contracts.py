"""identity.contracts: Public DTOs and auth dependencies exposed to other modules."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.config import Settings, get_settings
from app.shared.database import get_db_session
from app.shared.errors import AppError


@dataclass(frozen=True, slots=True)
class IdentityUserDTO:
    """Public immutable representation of an authenticated user across modules."""

    id: UUID
    pi_uid: str
    pi_username: str
    is_active: bool


@dataclass(frozen=True, slots=True)
class OrgMembershipSummaryDTO:
    """Public immutable summary of a user's organization membership."""

    organization_id: UUID
    name: str
    slug: str
    role: str
    plan: str = "free"


OrgMembershipLookup = Callable[[AsyncSession, UUID], Awaitable[list[OrgMembershipSummaryDTO]]]


def get_app_settings(request: Request) -> Settings:
    """Retrieve Settings attached to app.state or fallback to cached settings."""
    state_settings = getattr(request.app.state, "settings", None)
    if isinstance(state_settings, Settings):
        return state_settings
    return get_settings()


def enforce_csrf_origin(
    request: Request,
    settings: Settings = Depends(get_app_settings),
) -> None:
    """Verify Origin header matches configured frontend_origin for cookie mutations."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    session_cookie = request.cookies.get(settings.session_cookie_name)
    origin = request.headers.get("Origin")
    if session_cookie and origin and origin.rstrip("/") != settings.frontend_origin.rstrip("/"):
        raise AppError(
            code="CSRF_ORIGIN_MISMATCH",
            message="Request origin is not permitted for session-authenticated mutation.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


def _extract_session_token(request: Request, settings: Settings) -> str | None:
    cookie_token = request.cookies.get(settings.session_cookie_name)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.removeprefix("Bearer ").strip()
        return token or None
    return None


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
    _: None = Depends(enforce_csrf_origin),
) -> IdentityUserDTO:
    """Authenticate and return the active Pioneer user for protected endpoints."""
    from app.modules.identity.service import resolve_user_from_session_token

    token = _extract_session_token(request, settings)
    if not token:
        raise AppError(
            code="UNAUTHORIZED",
            message="Authentication is required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return await resolve_user_from_session_token(session, token, settings)


async def get_optional_current_user(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> IdentityUserDTO | None:
    """Return the authenticated user if a valid session exists, otherwise None."""
    from app.modules.identity.service import resolve_user_from_session_token

    token = _extract_session_token(request, settings)
    if not token:
        return None
    try:
        return await resolve_user_from_session_token(session, token, settings)
    except AppError:
        return None


async def lookup_user_by_pi_username(
    session: AsyncSession,
    pi_username: str,
) -> IdentityUserDTO | None:
    """Public cross-module lookup for an active Pioneer user by pi_username."""
    from app.modules.identity.service import get_user_by_pi_username

    return await get_user_by_pi_username(session, pi_username)


async def lookup_users_by_ids(
    session: AsyncSession,
    user_ids: list[UUID],
) -> dict[UUID, IdentityUserDTO]:
    """Public cross-module batch lookup for Pioneer user details."""
    from app.modules.identity.service import get_users_by_ids

    return await get_users_by_ids(session, user_ids)
