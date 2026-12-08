"""tenancy.router: FastAPI HTTP endpoints for organizations, members, and apps."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.contracts import (
    IdentityUserDTO,
    get_app_settings,
    get_current_user,
)
from app.modules.tenancy.schemas import (
    AppClaimRequest,
    AppCreateRequest,
    AppNominateRequest,
    AppPublic,
    AppUpdateRequest,
    MemberInviteRequest,
    MemberPublic,
    MemberRoleUpdateRequest,
    OrgCreateRequest,
    OrgPublic,
)
from app.modules.tenancy.service import (
    claim_community_app,
    create_application,
    create_organization,
    get_application,
    invite_org_member,
    list_org_applications,
    list_org_members,
    list_user_organizations,
    nominate_community_app,
    update_application,
    update_member_role,
)
from app.shared.config import Settings
from app.shared.database import get_db_session
from app.shared.rate_limit import rate_limiter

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


@router.post(
    "/portal/nominate",
    response_model=AppPublic,
    status_code=status.HTTP_201_CREATED,
)
async def nominate_community_app_endpoint(
    payload: AppNominateRequest,
    request: Request,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AppPublic:
    """Nominate an unclaimed Pi ecosystem app so Pioneers can report bugs immediately."""
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(
        f"portal:nominate:{current_user.pi_uid}:{client_ip}",
        max_requests=10,
        window_seconds=900,
    )
    return await nominate_community_app(session, payload, current_user.id, settings)


@router.post(
    "/apps/{app_id}/claim",
    response_model=AppPublic,
    status_code=status.HTTP_200_OK,
)
async def claim_community_app_endpoint(
    app_id: UUID,
    payload: AppClaimRequest,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> AppPublic:
    """Claim an unclaimed community-tracked Pi app into a developer organization."""
    return await claim_community_app(session, app_id, payload, current_user.id, settings)
