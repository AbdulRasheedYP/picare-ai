"""incidents.router: FastAPI HTTP endpoints for Developer Dashboard and resolution."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.contracts import IdentityUserDTO, get_app_settings, get_current_user
from app.modules.incidents.schemas import (
    DashboardResponse,
    DuplicateDecisionRequest,
    DuplicateDecisionResponse,
    IncidentDetailResponse,
    IncidentNoteRequest,
    IncidentNoteResponse,
    IncidentsListResponse,
    IncidentSummaryPublic,
    IncidentUpdateRequest,
)
from app.modules.incidents.service import (
    add_incident_note,
    get_app_dashboard,
    get_incident_detail,
    list_app_incidents,
    resolve_duplicate_decision,
    update_incident,
)
from app.modules.reporting.contracts import read_app_attachment_bytes
from app.modules.tenancy.contracts import AppContextDTO, require_app_role
from app.shared.config import Settings
from app.shared.database import get_db_session
from app.shared.storage import StorageService, get_storage_service

router = APIRouter(tags=["incidents"])

READ_ROLES = ("owner", "admin", "developer", "viewer")
WRITE_ROLES = ("owner", "admin", "developer")


def get_storage_dependency(
    settings: Settings = Depends(get_app_settings),
) -> StorageService:
    """Provide configured StorageService (overridable in tests)."""
    return get_storage_service(settings)


@router.get(
    "/apps/{app_id}/dashboard",
    response_model=DashboardResponse,
    status_code=status.HTTP_200_OK,
)
async def get_dashboard_endpoint(
    ctx: AppContextDTO = Depends(require_app_role(*READ_ROLES)),
    session: AsyncSession = Depends(get_db_session),
) -> DashboardResponse:
    """Get reliability KPIs and recent incidents for an authorized application."""
    return await get_app_dashboard(session, ctx.id)


@router.get(
    "/apps/{app_id}/incidents",
    response_model=IncidentsListResponse,
    status_code=status.HTTP_200_OK,
)
async def list_incidents_endpoint(
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    severity: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    needs_review: Annotated[bool | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    sort: Annotated[str, Query()] = "created_at",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    ctx: AppContextDTO = Depends(require_app_role(*READ_ROLES)),
    session: AsyncSession = Depends(get_db_session),
) -> IncidentsListResponse:
    """Search, filter, and paginate incidents for an authorized application."""
    return await list_app_incidents(
        session=session,
        application_id=ctx.id,
        status_csv=status_filter,
        severity_csv=severity,
        category=category,
        needs_review=needs_review,
        q=q,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/apps/{app_id}/incidents/{incident_id}",
    response_model=IncidentDetailResponse,
    status_code=status.HTTP_200_OK,
)
async def get_incident_detail_endpoint(
    incident_id: UUID,
    ctx: AppContextDTO = Depends(require_app_role(*READ_ROLES)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> IncidentDetailResponse:
    """Get full incident workspace including linked reports and AI investigation results."""
    return await get_incident_detail(session, ctx.id, incident_id, settings)


@router.get(
    "/apps/{app_id}/attachments/{attachment_id}",
    status_code=status.HTTP_200_OK,
)
async def download_app_attachment_endpoint(
    attachment_id: UUID,
    ctx: AppContextDTO = Depends(require_app_role(*READ_ROLES)),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageService = Depends(get_storage_dependency),
) -> Response:
    """Stream an application-scoped report screenshot to authorized team members."""
    data, mime_type = await read_app_attachment_bytes(session, ctx.id, attachment_id, storage)
    return Response(
        content=data,
        media_type=mime_type,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.patch(
    "/apps/{app_id}/incidents/{incident_id}",
    response_model=IncidentSummaryPublic,
    status_code=status.HTTP_200_OK,
)
async def update_incident_endpoint(
    incident_id: UUID,
    payload: IncidentUpdateRequest,
    ctx: AppContextDTO = Depends(require_app_role(*WRITE_ROLES)),
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IncidentSummaryPublic:
    """Update incident status, severity override, assignment, cause, or resolution."""
    return await update_incident(session, ctx, incident_id, payload, current_user.id)


@router.post(
    "/apps/{app_id}/incidents/{incident_id}/notes",
    response_model=IncidentNoteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_incident_note_endpoint(
    incident_id: UUID,
    payload: IncidentNoteRequest,
    ctx: AppContextDTO = Depends(require_app_role(*WRITE_ROLES)),
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IncidentNoteResponse:
    """Add an internal technical note or public status update to linked reports."""
    return await add_incident_note(session, ctx, incident_id, payload, current_user.id)


@router.post(
    "/apps/{app_id}/reports/{report_id}/duplicate-decision",
    response_model=DuplicateDecisionResponse,
    status_code=status.HTTP_200_OK,
)
async def duplicate_decision_endpoint(
    report_id: UUID,
    payload: DuplicateDecisionRequest,
    ctx: AppContextDTO = Depends(require_app_role(*WRITE_ROLES)),
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> DuplicateDecisionResponse:
    """Confirm, merge, or split a report's incident assignment."""
    return await resolve_duplicate_decision(session, ctx, report_id, payload, current_user.id)
