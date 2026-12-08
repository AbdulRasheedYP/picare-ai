"""reporting.router: FastAPI HTTP endpoints for Reporting Portal and customer tracking."""

from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.contracts import (
    IdentityUserDTO,
    get_app_settings,
    get_current_user,
    get_optional_current_user,
)
from app.modules.reporting.schemas import (
    AppPulseResponse,
    DirectoryResponse,
    FollowupCreateRequest,
    FollowupPublic,
    MeTooVoteResponse,
    MyReportsResponse,
    PortalAppPublic,
    ReportCategory,
    ReportSubmitResponse,
    TrackedReportDetail,
)
from app.modules.reporting.service import (
    add_customer_followup,
    dispatch_report_submitted,
    get_app_pulse_board,
    get_ecosystem_directory,
    get_portal_app_metadata,
    get_tracked_report,
    list_my_reports,
    read_tracked_attachment,
    submit_portal_report,
    vote_portal_incident_me_too,
)
from app.shared.config import Settings
from app.shared.database import get_db_session
from app.shared.events import EventBus
from app.shared.rate_limit import rate_limiter
from app.shared.storage import StorageService, get_storage_service

router = APIRouter(tags=["reporting"])


def get_storage_dependency(
    settings: Settings = Depends(get_app_settings),
) -> StorageService:
    """Provide configured StorageService (overridable in tests)."""
    return get_storage_service(settings)


def _get_event_bus(request: Request) -> EventBus:
    bus = getattr(request.app.state, "event_bus", None)
    if isinstance(bus, EventBus):
        return bus
    return EventBus()


def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


@router.get(
    "/portal/directory",
    response_model=DirectoryResponse,
    status_code=status.HTTP_200_OK,
)
async def get_ecosystem_directory_endpoint(
    session: AsyncSession = Depends(get_db_session),
) -> DirectoryResponse:
    """List active Pi applications, reliability rates, and top Pioneer bug hunters."""
    return await get_ecosystem_directory(session)


@router.get(
    "/portal/{reporting_slug}",
    response_model=PortalAppPublic,
    status_code=status.HTTP_200_OK,
)
async def get_portal_metadata_endpoint(
    reporting_slug: str,
    session: AsyncSession = Depends(get_db_session),
) -> PortalAppPublic:
    """Fetch public Reporting Portal app metadata for /report/:slug."""
    return await get_portal_app_metadata(session, reporting_slug)


@router.get(
    "/portal/{reporting_slug}/pulse",
    response_model=AppPulseResponse,
    status_code=status.HTTP_200_OK,
)
async def get_portal_pulse_endpoint(
    reporting_slug: str,
    current_user: IdentityUserDTO | None = Depends(get_optional_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> AppPulseResponse:
    """Fetch public live health status and known issues for a Pi app."""
    return await get_app_pulse_board(
        session,
        reporting_slug,
        viewer_user_id=current_user.id if current_user is not None else None,
    )


@router.post(
    "/portal/{reporting_slug}/incidents/{incident_id}/me-too",
    response_model=MeTooVoteResponse,
    status_code=status.HTTP_200_OK,
)
async def vote_portal_incident_me_too_endpoint(
    reporting_slug: str,
    incident_id: UUID,
    request: Request,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> MeTooVoteResponse:
    """Confirm 'I am affected too (+1)' on a public incident in this app's portal."""
    rate_key = f"portal:metoo:{current_user.pi_uid}:{_get_client_ip(request)}"
    rate_limiter.check(rate_key, max_requests=30, window_seconds=900)
    return await vote_portal_incident_me_too(
        session=session,
        reporting_slug=reporting_slug,
        incident_id=incident_id,
        user_id=current_user.id,
    )


@router.post(
    "/portal/{reporting_slug}/reports",
    response_model=ReportSubmitResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_portal_report_endpoint(
    reporting_slug: str,
    request: Request,
    background_tasks: BackgroundTasks,
    title: Annotated[str, Form(min_length=5, max_length=200)],
    description: Annotated[str, Form(min_length=15, max_length=5000)],
    category: Annotated[ReportCategory, Form()],
    steps_to_reproduce: Annotated[str | None, Form(max_length=3000)] = None,
    device_info_consented: Annotated[bool, Form()] = False,
    device_browser_info: Annotated[str | None, Form(max_length=4000)] = None,
    screenshots: list[UploadFile] = File(default=[]),
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageService = Depends(get_storage_dependency),
    settings: Settings = Depends(get_app_settings),
) -> ReportSubmitResponse:
    """Submit a customer bug report with up to 3 screenshots."""
    rate_key = f"portal:submit:{current_user.pi_uid}:{_get_client_ip(request)}"
    rate_limiter.check(rate_key, max_requests=10, window_seconds=900)

    screenshot_bytes: list[bytes] = []
    for file in screenshots:
        screenshot_bytes.append(await file.read())

    report_res, event = await submit_portal_report(
        session=session,
        reporting_slug=reporting_slug,
        reporter_user_id=current_user.id,
        title=title,
        description=description,
        category=category,
        steps_to_reproduce=steps_to_reproduce,
        device_info_consented=device_info_consented,
        device_browser_info_raw=device_browser_info,
        screenshot_bytes_list=screenshot_bytes,
        storage=storage,
        settings=settings,
    )

    event_bus = _get_event_bus(request)
    background_tasks.add_task(dispatch_report_submitted, event_bus, event)
    return report_res


@router.get(
    "/reports/my",
    response_model=MyReportsResponse,
    status_code=status.HTTP_200_OK,
)
async def list_my_reports_endpoint(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    report_status: Annotated[str | None, Query(alias="status")] = None,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> MyReportsResponse:
    """List reports submitted by the currently authenticated Pioneer."""
    return await list_my_reports(session, current_user.id, page, page_size, report_status)


@router.get(
    "/reports/track/{tracking_ref}",
    response_model=TrackedReportDetail,
    status_code=status.HTTP_200_OK,
)
async def track_report_endpoint(
    tracking_ref: str,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> TrackedReportDetail:
    """View detailed status, incident updates, and follow-ups for an owned report."""
    return await get_tracked_report(session, tracking_ref, current_user.id, settings)


@router.get(
    "/reports/track/{tracking_ref}/attachments/{attachment_id}",
    status_code=status.HTTP_200_OK,
)
async def download_tracked_attachment_endpoint(
    tracking_ref: str,
    attachment_id: UUID,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    storage: StorageService = Depends(get_storage_dependency),
) -> Response:
    """Stream a sanitized screenshot attachment strictly to the report owner."""
    data, mime_type = await read_tracked_attachment(
        session, tracking_ref, attachment_id, current_user.id, storage
    )
    return Response(
        content=data,
        media_type=mime_type,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.post(
    "/reports/track/{tracking_ref}/followups",
    response_model=FollowupPublic,
    status_code=status.HTTP_201_CREATED,
)
async def add_followup_endpoint(
    tracking_ref: str,
    payload: FollowupCreateRequest,
    current_user: IdentityUserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> FollowupPublic:
    """Submit additional details or confirm resolution on an owned report."""
    rate_limiter.check(
        f"reports:followup:{current_user.pi_uid}",
        max_requests=20,
        window_seconds=900,
    )
    return await add_customer_followup(session, tracking_ref, current_user.id, payload)
