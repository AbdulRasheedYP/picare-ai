"""tenancy.contracts: Public DTOs, app-level RBAC dependencies, and portal lookup."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.contracts import (
    IdentityUserDTO,
    OrgMembershipSummaryDTO,
    get_current_user,
)
from app.shared.database import get_db_session


@dataclass(frozen=True, slots=True)
class AppContextDTO:
    """Authorized application context resolved by require_app_role."""

    id: UUID
    organization_id: UUID
    name: str
    description: str
    app_identifier: str
    reporting_slug: str
    is_active: bool
    settings: dict[str, Any]
    caller_role: str


@dataclass(frozen=True, slots=True)
class PublicPortalAppDTO:
    """Minimal public application metadata for the Reporting Portal."""

    application_id: UUID
    name: str
    description: str
    reporting_slug: str
    is_active: bool
    allowed_categories: list[str]


def require_app_role(*allowed_roles: str) -> Callable[..., Awaitable[AppContextDTO]]:
    """FastAPI dependency enforcing membership and role for an application_id."""
    allowed_set = set(allowed_roles)

    async def dependency(
        app_id: UUID,
        current_user: IdentityUserDTO = Depends(get_current_user),
        session: AsyncSession = Depends(get_db_session),
    ) -> AppContextDTO:
        from app.modules.tenancy.service import authorize_app_access

        return await authorize_app_access(
            session=session,
            app_id=app_id,
            user_id=current_user.id,
            allowed_roles=allowed_set,
        )

    return dependency


async def get_app_by_slug(
    session: AsyncSession,
    reporting_slug: str,
) -> PublicPortalAppDTO | None:
    """Resolve public Reporting Portal metadata by reporting_slug."""
    from app.modules.tenancy.service import fetch_public_portal_app

    return await fetch_public_portal_app(session, reporting_slug)


async def list_user_org_memberships(
    session: AsyncSession,
    user_id: UUID,
) -> list[OrgMembershipSummaryDTO]:
    """Return organization summaries for GET /api/v1/auth/me."""
    from app.modules.tenancy.service import fetch_user_org_summaries

    return await fetch_user_org_summaries(session, user_id)


async def get_app_names_by_ids(
    session: AsyncSession,
    app_ids: list[UUID],
) -> dict[UUID, str]:
    """Resolve application names by ID for cross-module read views."""
    from app.modules.tenancy.service import fetch_app_names_by_ids

    return await fetch_app_names_by_ids(session, app_ids)
