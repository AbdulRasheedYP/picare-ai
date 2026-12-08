"""tenancy.service: Organization, RBAC membership, and application management."""

import re
from datetime import UTC, datetime, timedelta
from secrets import token_hex
from typing import Any, cast
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.contracts import AuditEventInput, record_audit_event
from app.modules.identity.contracts import (
    OrgMembershipSummaryDTO,
    lookup_user_by_pi_username,
    lookup_users_by_ids,
)
from app.modules.tenancy.contracts import AppContextDTO, DirectoryAppDTO, PublicPortalAppDTO
from app.modules.tenancy.models import Application, Organization, OrganizationMember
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
    OrgRole,
)
from app.shared.config import Settings
from app.shared.errors import AppError

ALL_ORG_ROLES = {"owner", "admin", "developer", "viewer"}
ADMIN_ROLES = {"owner", "admin"}
DEFAULT_APP_SETTINGS: dict[str, Any] = {
    "allowed_categories": [
        "crash",
        "payment",
        "auth",
        "performance",
        "ui_ux",
        "integration",
        "other",
    ],
    "collect_device_info_prompt": True,
}


def _build_reporting_url(reporting_slug: str, settings: Settings) -> str:
    base = settings.public_portal_base_url.rstrip("/")
    return f"{base}/report/{reporting_slug}"


def _to_app_public(app: Application, settings: Settings) -> AppPublic:
    return AppPublic(
        id=app.id,
        organization_id=app.organization_id,
        name=app.name,
        description=app.description,
        app_identifier=app.app_identifier,
        reporting_slug=app.reporting_slug,
        reporting_url=_build_reporting_url(app.reporting_slug, settings),
        pi_app_url=app.pi_app_url,
        is_active=app.is_active,
        is_claimed=True if app.is_claimed is None else app.is_claimed,
        settings=app.settings or dict(DEFAULT_APP_SETTINGS),
        created_at=app.created_at,
    )


async def _get_org_or_404(session: AsyncSession, org_id: UUID) -> Organization:
    result = await session.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if org is None:
        raise AppError(
            code="ORG_NOT_FOUND",
            message="Organization not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return org


async def _require_org_role(
    session: AsyncSession,
    org_id: UUID,
    user_id: UUID,
    allowed_roles: set[str],
) -> OrganizationMember:
    await _get_org_or_404(session, org_id)
    result = await session.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == user_id,
        )
    )
    member = result.scalar_one_or_none()
    if member is None or member.role not in allowed_roles:
        raise AppError(
            code="FORBIDDEN_ORG_ACCESS",
            message="You do not have permission to perform this organization action.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return member


async def authorize_app_access(
    session: AsyncSession,
    app_id: UUID,
    user_id: UUID,
    allowed_roles: set[str],
) -> AppContextDTO:
    """Verify application existence and caller RBAC membership in its organization."""
    result = await session.execute(select(Application).where(Application.id == app_id))
    app = result.scalar_one_or_none()
    if app is None:
        raise AppError(
            code="APP_NOT_FOUND",
            message="Application not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if app.organization_id is None or app.is_claimed is False:
        raise AppError(
            code="FORBIDDEN_APP_ACCESS",
            message="This community-tracked app has not been claimed by an organization yet.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    member_result = await session.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == app.organization_id,
            OrganizationMember.user_id == user_id,
        )
    )
    member = member_result.scalar_one_or_none()
    if member is None or member.role not in allowed_roles:
        raise AppError(
            code="FORBIDDEN_APP_ACCESS",
            message="You do not have permission to access this application.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    return AppContextDTO(
        id=app.id,
        organization_id=app.organization_id,
        name=app.name,
        description=app.description,
        app_identifier=app.app_identifier,
        reporting_slug=app.reporting_slug,
        is_active=app.is_active,
        settings=app.settings,
        caller_role=member.role,
    )


async def fetch_public_portal_app(
    session: AsyncSession,
    reporting_slug: str,
) -> PublicPortalAppDTO | None:
    """Load minimal public application info by reporting_slug for the Reporting Portal."""
    result = await session.execute(
        select(Application).where(Application.reporting_slug == reporting_slug.strip().lower())
    )
    app = result.scalar_one_or_none()
    if app is None:
        return None
    raw_categories = app.settings.get("allowed_categories") or []
    categories = [str(cat) for cat in raw_categories]
    return PublicPortalAppDTO(
        application_id=app.id,
        name=app.name,
        description=app.description,
        reporting_slug=app.reporting_slug,
        is_active=app.is_active,
        allowed_categories=categories,
        is_claimed=True if app.is_claimed is None else app.is_claimed,
    )


async def fetch_app_names_by_ids(
    session: AsyncSession,
    app_ids: list[UUID],
) -> dict[UUID, str]:
    """Batch-load application display names by ID."""
    if not app_ids:
        return {}
    rows = (
        await session.execute(
            select(Application.id, Application.name).where(Application.id.in_(app_ids))
        )
    ).all()
    return {app_id: name for app_id, name in rows}


async def fetch_user_org_summaries(
    session: AsyncSession,
    user_id: UUID,
) -> list[OrgMembershipSummaryDTO]:
    """Fetch organization membership summaries for GET /api/v1/auth/me."""
    stmt = (
        select(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(OrganizationMember.user_id == user_id)
        .order_by(Organization.created_at.asc())
    )
    rows = (await session.execute(stmt)).all()
    return [
        OrgMembershipSummaryDTO(
            organization_id=org.id,
            name=org.name,
            slug=org.slug,
            role=role,
            plan=getattr(org, "plan", "free") or "free",
        )
        for org, role in rows
    ]


async def create_organization(
    session: AsyncSession,
    payload: OrgCreateRequest,
    user_id: UUID,
) -> OrgPublic:
    """Create a new organization and register the creator as owner."""
    existing = await session.execute(select(Organization).where(Organization.slug == payload.slug))
    if existing.scalar_one_or_none() is not None:
        raise AppError(
            code="ORG_SLUG_TAKEN",
            message="An organization with this slug already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    org = Organization(
        name=payload.name.strip(),
        slug=payload.slug,
        owner_user_id=user_id,
        plan="free",
    )
    session.add(org)
    await session.flush()

    owner_member = OrganizationMember(
        organization_id=org.id,
        user_id=user_id,
        role="owner",
        invited_by_user_id=user_id,
    )
    session.add(owner_member)

    await record_audit_event(
        session,
        AuditEventInput(
            organization_id=org.id,
            actor_user_id=user_id,
            action="org.created",
            target_type="organization",
            target_id=org.id,
            metadata={"slug": org.slug},
        ),
    )

    await session.commit()
    await session.refresh(org)
    return OrgPublic(
        id=org.id,
        name=org.name,
        slug=org.slug,
        role="owner",
        plan=getattr(org, "plan", "free") or "free",
        pro_expires_at=getattr(org, "pro_expires_at", None),
        created_at=org.created_at,
    )


async def list_user_organizations(session: AsyncSession, user_id: UUID) -> list[OrgPublic]:
    """List all organizations where the user holds membership."""
    stmt = (
        select(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(OrganizationMember.user_id == user_id)
        .order_by(Organization.created_at.asc())
    )
    rows = (await session.execute(stmt)).all()
    return [
        OrgPublic(
            id=org.id,
            name=org.name,
            slug=org.slug,
            role=cast(OrgRole, role),
            plan=getattr(org, "plan", "free") or "free",
            pro_expires_at=getattr(org, "pro_expires_at", None),
            created_at=org.created_at,
        )
        for org, role in rows
    ]


async def list_org_members(
    session: AsyncSession,
    org_id: UUID,
    caller_user_id: UUID,
) -> list[MemberPublic]:
    """List organization members with Pioneer usernames resolved via identity contracts."""
    await _require_org_role(session, org_id, caller_user_id, ALL_ORG_ROLES)
    stmt = (
        select(OrganizationMember)
        .where(OrganizationMember.organization_id == org_id)
        .order_by(OrganizationMember.created_at.asc())
    )
    members = (await session.execute(stmt)).scalars().all()
    user_map = await lookup_users_by_ids(session, [m.user_id for m in members])

    return [
        MemberPublic(
            id=m.id,
            organization_id=m.organization_id,
            user_id=m.user_id,
            pi_username=user_map[m.user_id].pi_username if m.user_id in user_map else "unknown",
            role=cast(OrgRole, m.role),
            created_at=m.created_at,
        )
        for m in members
    ]


async def invite_org_member(
    session: AsyncSession,
    org_id: UUID,
    payload: MemberInviteRequest,
    caller_user_id: UUID,
) -> MemberPublic:
    """Invite an existing Pioneer user into an organization."""
    caller_member = await _require_org_role(session, org_id, caller_user_id, ADMIN_ROLES)
    if payload.role == "admin" and caller_member.role != "owner":
        raise AppError(
            code="FORBIDDEN_ROLE_ASSIGNMENT",
            message="Only organization owners can assign the admin role.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    target_user = await lookup_user_by_pi_username(session, payload.pi_username)
    if target_user is None:
        raise AppError(
            code="USER_NOT_FOUND",
            message="User not found. They must sign in with Pi at least once before being invited.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    existing = await session.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == target_user.id,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise AppError(
            code="ALREADY_MEMBER",
            message="This user is already a member of the organization.",
            status_code=status.HTTP_409_CONFLICT,
        )

    member = OrganizationMember(
        organization_id=org_id,
        user_id=target_user.id,
        role=payload.role,
        invited_by_user_id=caller_user_id,
    )
    session.add(member)
    await session.flush()

    await record_audit_event(
        session,
        AuditEventInput(
            organization_id=org_id,
            actor_user_id=caller_user_id,
            action="member.invited",
            target_type="organization_member",
            target_id=member.id,
            metadata={"pi_username": target_user.pi_username, "role": payload.role},
        ),
    )

    await session.commit()
    await session.refresh(member)
    return MemberPublic(
        id=member.id,
        organization_id=member.organization_id,
        user_id=member.user_id,
        pi_username=target_user.pi_username,
        role=cast(OrgRole, member.role),
        created_at=member.created_at,
    )


async def update_member_role(
    session: AsyncSession,
    org_id: UUID,
    member_id: UUID,
    payload: MemberRoleUpdateRequest,
    caller_user_id: UUID,
) -> MemberPublic:
    """Update a team member's role within an organization."""
    caller_member = await _require_org_role(session, org_id, caller_user_id, ADMIN_ROLES)

    result = await session.execute(
        select(OrganizationMember).where(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == org_id,
        )
    )
    target_member = result.scalar_one_or_none()
    if target_member is None:
        raise AppError(
            code="MEMBER_NOT_FOUND",
            message="Organization member not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if target_member.role == "owner":
        raise AppError(
            code="CANNOT_MODIFY_OWNER",
            message="Organization owner role cannot be reassigned via this endpoint.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if (payload.role == "admin" or target_member.role == "admin") and caller_member.role != "owner":
        raise AppError(
            code="FORBIDDEN_ROLE_ASSIGNMENT",
            message="Only organization owners can promote or demote admins.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    old_role = target_member.role
    target_member.role = payload.role

    await record_audit_event(
        session,
        AuditEventInput(
            organization_id=org_id,
            actor_user_id=caller_user_id,
            action="member.role_updated",
            target_type="organization_member",
            target_id=target_member.id,
            metadata={"old_role": old_role, "new_role": payload.role},
        ),
    )

    await session.commit()
    await session.refresh(target_member)
    users = await lookup_users_by_ids(session, [target_member.user_id])
    username = (
        users[target_member.user_id].pi_username if target_member.user_id in users else "unknown"
    )
    return MemberPublic(
        id=target_member.id,
        organization_id=target_member.organization_id,
        user_id=target_member.user_id,
        pi_username=username,
        role=cast(OrgRole, target_member.role),
        created_at=target_member.created_at,
    )


async def create_application(
    session: AsyncSession,
    org_id: UUID,
    payload: AppCreateRequest,
    caller_user_id: UUID,
    settings: Settings,
) -> AppPublic:
    """Register a new application under an organization with a unique reporting_slug."""
    await _require_org_role(session, org_id, caller_user_id, ADMIN_ROLES)

    existing_slug = await session.execute(
        select(Application).where(Application.reporting_slug == payload.reporting_slug)
    )
    if existing_slug.scalar_one_or_none() is not None:
        raise AppError(
            code="REPORTING_SLUG_TAKEN",
            message="This reporting slug is already in use.",
            status_code=status.HTTP_409_CONFLICT,
        )

    app_identifier = f"app_{token_hex(4)}"
    app = Application(
        organization_id=org_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        app_identifier=app_identifier,
        reporting_slug=payload.reporting_slug,
        pi_app_url=payload.pi_app_url.strip() if payload.pi_app_url else None,
        is_active=True,
        is_claimed=True,
        settings=dict(DEFAULT_APP_SETTINGS),
    )
    session.add(app)
    await session.flush()

    await record_audit_event(
        session,
        AuditEventInput(
            organization_id=org_id,
            application_id=app.id,
            actor_user_id=caller_user_id,
            action="app.created",
            target_type="application",
            target_id=app.id,
            metadata={"reporting_slug": app.reporting_slug, "app_identifier": app.app_identifier},
        ),
    )

    await session.commit()
    await session.refresh(app)
    return _to_app_public(app, settings)


async def list_org_applications(
    session: AsyncSession,
    org_id: UUID,
    caller_user_id: UUID,
    settings: Settings,
) -> list[AppPublic]:
    """List applications belonging to an organization after verifying membership."""
    await _require_org_role(session, org_id, caller_user_id, ALL_ORG_ROLES)
    stmt = (
        select(Application)
        .where(Application.organization_id == org_id)
        .order_by(Application.created_at.asc())
    )
    apps = (await session.execute(stmt)).scalars().all()
    return [_to_app_public(app, settings) for app in apps]


async def get_application(
    session: AsyncSession,
    app_id: UUID,
    caller_user_id: UUID,
    settings: Settings,
) -> AppPublic:
    """Fetch a single application after verifying app-level membership."""
    await authorize_app_access(session, app_id, caller_user_id, ALL_ORG_ROLES)
    result = await session.execute(select(Application).where(Application.id == app_id))
    app = result.scalar_one()
    return _to_app_public(app, settings)


async def update_application(
    session: AsyncSession,
    app_id: UUID,
    payload: AppUpdateRequest,
    caller_user_id: UUID,
    settings: Settings,
) -> AppPublic:
    """Update application settings (owner/admin only) and record an audit log."""
    ctx = await authorize_app_access(session, app_id, caller_user_id, ADMIN_ROLES)
    result = await session.execute(select(Application).where(Application.id == app_id))
    app = result.scalar_one()

    changed_fields: list[str] = []
    if payload.name is not None:
        app.name = payload.name.strip()
        changed_fields.append("name")
    if payload.description is not None:
        app.description = payload.description.strip()
        changed_fields.append("description")
    if payload.pi_app_url is not None:
        app.pi_app_url = payload.pi_app_url.strip() or None
        changed_fields.append("pi_app_url")
    if payload.is_active is not None:
        app.is_active = payload.is_active
        changed_fields.append("is_active")
    if payload.settings is not None:
        app.settings = payload.settings
        changed_fields.append("settings")

    await record_audit_event(
        session,
        AuditEventInput(
            organization_id=ctx.organization_id,
            application_id=app.id,
            actor_user_id=caller_user_id,
            action="app.settings_updated",
            target_type="application",
            target_id=app.id,
            metadata={"changed_fields": changed_fields},
        ),
    )

    await session.commit()
    await session.refresh(app)
    return _to_app_public(app, settings)


async def verify_org_member_for_payment(
    session: AsyncSession,
    org_id: UUID,
    user_id: UUID,
) -> str:
    """Confirm user is owner/admin/developer of organization before upgrading plan."""
    member = await _require_org_role(session, org_id, user_id, {"owner", "admin", "developer"})
    return member.role


async def upgrade_organization_plan_to_pro(
    session: AsyncSession,
    org_id: UUID,
    duration_days: int = 30,
) -> None:
    """Set organization plan='pro' and extend pro_expires_at safely."""
    result = await session.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if org is None:
        raise AppError(
            code="ORG_NOT_FOUND",
            message="Organization not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    now = datetime.now(UTC)
    base_time = org.pro_expires_at if org.pro_expires_at and org.pro_expires_at > now else now
    org.plan = "pro"
    org.pro_expires_at = base_time + timedelta(days=duration_days)


async def get_application_org_id(
    session: AsyncSession,
    app_id: UUID,
) -> UUID | None:
    """Resolve organization_id for an existing application (None if unclaimed) or raise 404."""
    result = await session.execute(select(Application).where(Application.id == app_id))
    app = result.scalar_one_or_none()
    if app is None:
        raise AppError(
            code="APP_NOT_FOUND",
            message="Application not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return app.organization_id


async def fetch_active_directory_apps(
    session: AsyncSession,
    limit: int = 50,
) -> list[DirectoryAppDTO]:
    """Fetch active applications (claimed & community-tracked) for the Directory."""
    from app.modules.tenancy.contracts import DirectoryAppDTO

    stmt = (
        select(Application, Organization.plan)
        .outerjoin(Organization, Organization.id == Application.organization_id)
        .where(Application.is_active.is_(True))
        .order_by(Application.created_at.desc())
        .limit(limit)
    )
    rows = (await session.execute(stmt)).all()
    return [
        DirectoryAppDTO(
            id=app.id,
            organization_id=app.organization_id,
            name=app.name,
            description=app.description,
            reporting_slug=app.reporting_slug,
            pi_app_url=app.pi_app_url,
            plan=plan or "free",
            is_claimed=True if app.is_claimed is None else app.is_claimed,
        )
        for app, plan in rows
    ]


def _slugify_app_name(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower().strip()).strip("-")
    return slug[:80] if slug else "pi-app"


async def nominate_community_app(
    session: AsyncSession,
    payload: AppNominateRequest,
    nominator_user_id: UUID,
    settings: Settings,
) -> AppPublic:
    """Allow any authenticated Pioneer to nominate an unclaimed Pi app for tracking."""
    base_slug = _slugify_app_name(payload.name)
    candidate_slug = base_slug
    existing = await session.execute(
        select(Application.id).where(Application.reporting_slug == candidate_slug)
    )
    if existing.scalar_one_or_none() is not None:
        candidate_slug = f"{base_slug[:70]}-{token_hex(2)}"

    clean_desc = payload.description.strip() or (
        "Community-tracked Pi application. Developer: claim this workspace to view AI triage."
    )
    app = Application(
        organization_id=None,
        name=payload.name.strip(),
        description=clean_desc,
        app_identifier=f"comm_{token_hex(5)}",
        reporting_slug=candidate_slug,
        pi_app_url=payload.pi_app_url.strip() if payload.pi_app_url else None,
        is_active=True,
        is_claimed=False,
        nominated_by_user_id=nominator_user_id,
        settings=dict(DEFAULT_APP_SETTINGS),
    )
    session.add(app)
    await session.commit()
    await session.refresh(app)
    return _to_app_public(app, settings)


async def claim_community_app(
    session: AsyncSession,
    app_id: UUID,
    payload: AppClaimRequest,
    caller_user_id: UUID,
    settings: Settings,
) -> AppPublic:
    """Attach an unclaimed community-tracked Pi app to a developer organization."""
    await _require_org_role(session, payload.organization_id, caller_user_id, ADMIN_ROLES)

    result = await session.execute(select(Application).where(Application.id == app_id))
    app = result.scalar_one_or_none()
    if app is None:
        raise AppError(
            code="APP_NOT_FOUND",
            message="Application not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if app.is_claimed:
        raise AppError(
            code="APP_ALREADY_CLAIMED",
            message="This application has already been claimed by an organization.",
            status_code=status.HTTP_409_CONFLICT,
        )

    app.organization_id = payload.organization_id
    app.is_claimed = True
    await record_audit_event(
        session,
        AuditEventInput(
            organization_id=payload.organization_id,
            application_id=app.id,
            actor_user_id=caller_user_id,
            action="application.claimed",
            target_type="application",
            target_id=app.id,
            metadata={"reporting_slug": app.reporting_slug},
        ),
    )
    await session.commit()
    await session.refresh(app)
    return _to_app_public(app, settings)
