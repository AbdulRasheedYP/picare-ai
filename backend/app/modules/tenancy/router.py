"""tenancy.router: FastAPI HTTP endpoints for organizations, members, and apps."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.contracts import (
    IdentityUserDTO,
    get_app_settings,
    get_current_user,
)
from app.modules.tenancy.schemas import (
    AppCreateRequest,
    AppPublic,
    AppUpdateRequest,
    MemberInviteRequest,
    MemberPublic,
    MemberRoleUpdateRequest,
    OrgCreateRequest,
    OrgPublic,
)
from app.modules.tenancy.service import (
    create_application,
    create_organization,
    get_application,
    invite_org_member,
    list_org_applications,
    list_org_members,
    list_user_organizations,
    update_application,
    update_member_role,
)
from app.shared.config import Settings
from app.shared.database import get_db_session

router = APIRouter(tags=["tenancy"])


@router.post("/orgs", response_model=OrgPublic, status_code=status.HTTP_201_CREATED)
async def create_org_endpoint(
    payload: OrgCreateRequest,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> OrgPublic:
    """Create an organization with the authenticated Pioneer as owner."""
    return await create_organization(session, payload, current_user.id)


@router.get("/orgs", response_model=list[OrgPublic], status_code=status.HTTP_200_OK)
async def list_orgs_endpoint(
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[OrgPublic]:
    """List organizations the current Pioneer belongs to."""
    return await list_user_organizations(session, current_user.id)


@router.get(
    "/orgs/{org_id}/members",
    response_model=list[MemberPublic],
    status_code=status.HTTP_200_OK,
)
async def list_members_endpoint(
    org_id: UUID,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[MemberPublic]:
    """List all members and roles inside an organization."""
    return await list_org_members(session, org_id, current_user.id)


@router.post(
    "/orgs/{org_id}/members",
    response_model=MemberPublic,
    status_code=status.HTTP_201_CREATED,
)
async def invite_member_endpoint(
    org_id: UUID,
    payload: MemberInviteRequest,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> MemberPublic:
    """Invite an existing Pioneer user into an organization."""
    return await invite_org_member(session, org_id, payload, current_user.id)


@router.patch(
    "/orgs/{org_id}/members/{member_id}",
    response_model=MemberPublic,
    status_code=status.HTTP_200_OK,
)
async def update_member_role_endpoint(
    org_id: UUID,
    member_id: UUID,
    payload: MemberRoleUpdateRequest,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> MemberPublic:
    """Update an organization member's RBAC role."""
    return await update_member_role(session, org_id, member_id, payload, current_user.id)


@router.post(
    "/orgs/{org_id}/apps",
    response_model=AppPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_app_endpoint(
    org_id: UUID,
    payload: AppCreateRequest,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AppPublic:
    """Register a new Pi application and generate its unique reporting link."""
    return await create_application(session, org_id, payload, current_user.id, settings)


@router.get(
    "/orgs/{org_id}/apps",
    response_model=list[AppPublic],
    status_code=status.HTTP_200_OK,
)
async def list_org_apps_endpoint(
    org_id: UUID,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> list[AppPublic]:
    """List applications registered under an organization."""
    return await list_org_applications(session, org_id, current_user.id, settings)


@router.get(
    "/apps/{app_id}",
    response_model=AppPublic,
    status_code=status.HTTP_200_OK,
)
async def get_app_endpoint(
    app_id: UUID,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AppPublic:
    """Get metadata and reporting link for an application."""
    return await get_application(session, app_id, current_user.id, settings)


@router.patch(
    "/apps/{app_id}",
    response_model=AppPublic,
    status_code=status.HTTP_200_OK,
)
async def update_app_endpoint(
    app_id: UUID,
    payload: AppUpdateRequest,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AppPublic:
    """Update application settings or active status."""
    return await update_application(session, app_id, payload, current_user.id, settings)
