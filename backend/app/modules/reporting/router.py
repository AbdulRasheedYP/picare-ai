"""reporting.router: FastAPI HTTP endpoints for the customer Reporting Portal."""

from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    Request,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.contracts import (
    IdentityUserDTO,
    get_app_settings,
    get_current_user,
)
from app.modules.reporting.schemas import (
    PortalAppPublic,
    ReportCategory,
    ReportSubmitResponse,
)
from app.modules.reporting.service import (
    dispatch_report_submitted,
    get_portal_app_metadata,
    submit_portal_report,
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
