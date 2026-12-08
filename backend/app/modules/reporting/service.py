"""reporting.service: Customer Reporting Portal submission and issue tracking."""

import json
import math
from datetime import UTC, datetime
from secrets import randbelow
from typing import Any
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.contracts import lookup_users_by_ids
from app.modules.incidents.contracts import (
    cast_incident_me_too_vote,
    get_app_public_pulse,
    get_directory_health_and_pulse,
    get_directory_incident_stats,
    get_incident_tracking_summary,
)
from app.modules.reporting.contracts import (
    AttachmentForAIDTO,
    FollowupForDashboardDTO,
    ReportForAIDTO,
    ReportForDashboardDTO,
    ReportSubmittedEvent,
)
from app.modules.reporting.media import build_attachment_storage_key, validate_and_sanitize_image
from app.modules.reporting.models import IssueReport, ReportAttachment, ReportFollowup
from app.modules.reporting.schemas import (
    AppPulseResponse,
    AttachmentLinkPublic,
    BugHunterEntry,
    DirectoryAppCard,
    DirectoryResponse,
    EcosystemPulseEvent,
    EcosystemSummary,
    FollowupCreateRequest,
    FollowupPublic,
    IncidentTrackingSummary,
    MeTooVoteResponse,
    MyReportsResponse,
    MyReportSummary,
    PaginationMeta,
    PortalAppPublic,
    PublicPulseIncidentPublic,
    ReportSubmitResponse,
    TrackedReportDetail,
)
from app.modules.tenancy.contracts import (
    PublicPortalAppDTO,
    get_app_by_slug,
    get_app_names_by_ids,
    list_active_directory_apps,
)
from app.shared.config import Settings
from app.shared.errors import AppError
from app.shared.events import EventBus
from app.shared.storage import StorageService


async def get_portal_app_metadata(
    session: AsyncSession,
    reporting_slug: str,
) -> PortalAppPublic:
    """Fetch public Reporting Portal app metadata, enforcing existence and active state."""
    app_dto: PublicPortalAppDTO | None = await get_app_by_slug(session, reporting_slug)
    if app_dto is None:
        raise AppError(
            code="APP_NOT_FOUND",
            message="Reporting portal not found for this application.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if not app_dto.is_active:
        raise AppError(
            code="PORTAL_DISABLED",
            message="This application's reporting portal is currently paused.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return PortalAppPublic(
        application_id=app_dto.application_id,
        name=app_dto.name,
        description=app_dto.description,
        reporting_slug=app_dto.reporting_slug,
        is_active=app_dto.is_active,
        is_claimed=app_dto.is_claimed,
        allowed_categories=app_dto.allowed_categories,
    )


async def generate_tracking_ref(session: AsyncSession) -> str:
    """Generate a unique human-readable tracking reference (PIC-YYYY-NNNNNN)."""
    year = datetime.now(UTC).year
    seq_num: int | None = None
    try:
        result = await session.execute(text("SELECT nextval('tracking_ref_seq')"))
        val = result.scalar()
        if isinstance(val, int):
            seq_num = val
    except Exception:
        seq_num = None

    if seq_num is None:
        seq_num = randbelow(900_000) + 100_000
    return f"PIC-{year}-{seq_num:06d}"


def _parse_device_info(
    raw_json: str | None,
    consented: bool,
) -> dict[str, Any] | None:
    if not consented or not raw_json:
        return None
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise AppError(
            code="INVALID_DEVICE_INFO",
            message="device_browser_info must be valid JSON.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        ) from exc
    if not isinstance(parsed, dict):
        raise AppError(
            code="INVALID_DEVICE_INFO",
            message="device_browser_info must be a JSON object.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    return parsed


async def submit_portal_report(
    session: AsyncSession,
    reporting_slug: str,
    reporter_user_id: UUID,
    title: str,
    description: str,
    category: str,
    steps_to_reproduce: str | None,
    device_info_consented: bool,
    device_browser_info_raw: str | None,
    screenshot_bytes_list: list[bytes],
    storage: StorageService,
    settings: Settings,
) -> tuple[ReportSubmitResponse, ReportSubmittedEvent]:
    """Validate, sanitize, persist an issue report + screenshots, and prepare domain event."""
    portal_app = await get_portal_app_metadata(session, reporting_slug)

    if category not in portal_app.allowed_categories:
        raise AppError(
            code="INVALID_CATEGORY",
            message="Selected issue category is not enabled for this application.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    if len(screenshot_bytes_list) > settings.max_attachments_per_report:
        raise AppError(
            code="TOO_MANY_ATTACHMENTS",
            message=f"At most {settings.max_attachments_per_report} screenshots are allowed.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    sanitized_images = [
        validate_and_sanitize_image(raw, settings.max_upload_size_bytes)
        for raw in screenshot_bytes_list
    ]
    device_info = _parse_device_info(device_browser_info_raw, device_info_consented)

    report_id = uuid4()
    tracking_ref = await generate_tracking_ref(session)
    report = IssueReport(
        id=report_id,
        application_id=portal_app.application_id,
        reporter_user_id=reporter_user_id,
        tracking_ref=tracking_ref,
        title=title.strip(),
        description=description.strip(),
        category=category,
        steps_to_reproduce=steps_to_reproduce.strip() if steps_to_reproduce else None,
        device_browser_info=device_info,
        device_info_consented=device_info_consented,
        ai_status="pending",
        status="reported",
    )
    session.add(report)

    saved_keys: list[str] = []
    try:
        for img in sanitized_images:
            key = build_attachment_storage_key(portal_app.application_id, report_id, img.extension)
            await storage.save_bytes(key, img.bytes_data)
            saved_keys.append(key)
            session.add(
                ReportAttachment(
                    report_id=report_id,
                    application_id=portal_app.application_id,
                    storage_key=key,
                    mime_type=img.mime_type,
                    file_size_bytes=img.file_size_bytes,
                    exif_stripped=True,
                )
            )

        await session.commit()
        await session.refresh(report)
    except Exception:
        await session.rollback()
        for key in saved_keys:
            await storage.delete(key)
        raise

    event = ReportSubmittedEvent(report_id=report.id, application_id=portal_app.application_id)
    return ReportSubmitResponse.model_validate(report), event


async def dispatch_report_submitted(event_bus: EventBus, event: ReportSubmittedEvent) -> None:
    """Publish ReportSubmittedEvent inside background task execution."""
    await event_bus.publish(event)


async def _get_owned_report_or_error(
    session: AsyncSession,
    tracking_ref: str,
    user_id: UUID,
) -> IssueReport:
    result = await session.execute(
        select(IssueReport).where(IssueReport.tracking_ref == tracking_ref.strip())
    )
    report = result.scalar_one_or_none()
    if report is None:
        raise AppError(
            code="REPORT_NOT_FOUND",
            message="Issue report not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if report.reporter_user_id != user_id:
        raise AppError(
            code="FORBIDDEN_REPORT_ACCESS",
            message="You can only track or update reports you submitted.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return report


async def list_my_reports(
    session: AsyncSession,
    user_id: UUID,
    page: int,
    page_size: int,
    status_filter: str | None = None,
) -> MyReportsResponse:
    """List paginated issue reports belonging to the authenticated Pioneer."""
    filters = [IssueReport.reporter_user_id == user_id]
    if status_filter:
        filters.append(IssueReport.status == status_filter)

    total_result = await session.execute(
        select(func.count()).select_from(IssueReport).where(*filters)
    )
    total_items = int(total_result.scalar() or 0)
    total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1

    stmt = (
        select(IssueReport)
        .where(*filters)
        .order_by(IssueReport.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    reports = list((await session.execute(stmt)).scalars().all())
    app_names = await get_app_names_by_ids(
        session, list({report.application_id for report in reports})
    )

    items = [
        MyReportSummary(
            id=report.id,
            tracking_ref=report.tracking_ref,
            application_id=report.application_id,
            application_name=app_names.get(report.application_id, "Unknown Application"),
            title=report.title,
            category=report.category,
            status=report.status,
            ai_status=report.ai_status,
            created_at=report.created_at,
            updated_at=report.updated_at,
        )
        for report in reports
    ]
    return MyReportsResponse(
        items=items,
        pagination=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
        ),
    )


async def get_tracked_report(
    session: AsyncSession,
    tracking_ref: str,
    user_id: UUID,
    settings: Settings,
) -> TrackedReportDetail:
    """Fetch full customer-facing tracking view for an owned report."""
    report = await _get_owned_report_or_error(session, tracking_ref, user_id)

    app_names = await get_app_names_by_ids(session, [report.application_id])
    app_name = app_names.get(report.application_id, "Unknown Application")

    att_rows = (
        (
            await session.execute(
                select(ReportAttachment).where(
                    ReportAttachment.report_id == report.id,
                    ReportAttachment.application_id == report.application_id,
                )
            )
        )
        .scalars()
        .all()
    )
    attachments = [
        AttachmentLinkPublic(
            id=att.id,
            url=(
                f"{settings.api_v1_prefix}/reports/track/{report.tracking_ref}/attachments/{att.id}"
            ),
            mime_type=att.mime_type,
        )
        for att in att_rows
    ]

    followup_rows = (
        (
            await session.execute(
                select(ReportFollowup)
                .where(
                    ReportFollowup.report_id == report.id,
                    ReportFollowup.application_id == report.application_id,
                    ReportFollowup.is_public.is_(True),
                )
                .order_by(ReportFollowup.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    followups = [FollowupPublic.model_validate(fu) for fu in followup_rows]

    incident_summary: IncidentTrackingSummary | None = None
    if report.incident_id is not None:
        inc_dto = await get_incident_tracking_summary(
            session, report.incident_id, report.application_id
        )
        if inc_dto is not None:
            incident_summary = IncidentTrackingSummary(
                status=inc_dto.status,
                severity=inc_dto.severity,
                resolution_notes=inc_dto.resolution_notes,
            )

    return TrackedReportDetail(
        tracking_ref=report.tracking_ref,
        application_name=app_name,
        title=report.title,
        description=report.description,
        category=report.category,
        steps_to_reproduce=report.steps_to_reproduce,
        status=report.status,
        ai_status=report.ai_status,
        incident_summary=incident_summary,
        attachments=attachments,
        followups=followups,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


async def read_tracked_attachment(
    session: AsyncSession,
    tracking_ref: str,
    attachment_id: UUID,
    user_id: UUID,
    storage: StorageService,
) -> tuple[bytes, str]:
    """Read attachment bytes for a customer-owned report."""
    report = await _get_owned_report_or_error(session, tracking_ref, user_id)
    result = await session.execute(
        select(ReportAttachment).where(
            ReportAttachment.id == attachment_id,
            ReportAttachment.report_id == report.id,
            ReportAttachment.application_id == report.application_id,
        )
    )
    attachment = result.scalar_one_or_none()
    if attachment is None:
        raise AppError(
            code="ATTACHMENT_NOT_FOUND",
            message="Attachment not found for this report.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    data = await storage.read_bytes(attachment.storage_key)
    return data, attachment.mime_type


async def add_customer_followup(
    session: AsyncSession,
    tracking_ref: str,
    user_id: UUID,
    payload: FollowupCreateRequest,
) -> FollowupPublic:
    """Append a reporter follow-up message or confirm issue resolution."""
    report = await _get_owned_report_or_error(session, tracking_ref, user_id)

    if payload.confirm_resolved:
        if report.status not in ("resolved", "verified"):
            raise AppError(
                code="CANNOT_VERIFY_UNRESOLVED",
                message="You can only confirm resolution after a developer marks it resolved.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        report.status = "verified"

    followup = ReportFollowup(
        report_id=report.id,
        application_id=report.application_id,
        author_user_id=user_id,
        author_role="reporter",
        message=payload.message.strip(),
        is_public=True,
    )
    session.add(followup)
    await session.commit()
    await session.refresh(followup)
    return FollowupPublic.model_validate(followup)


async def fetch_report_for_ai(
    session: AsyncSession,
    report_id: UUID,
    application_id: UUID,
) -> ReportForAIDTO | None:
    """Fetch a single report + its attachment keys scoped strictly to application_id."""
    result = await session.execute(
        select(IssueReport).where(
            IssueReport.id == report_id,
            IssueReport.application_id == application_id,
        )
    )
    report = result.scalar_one_or_none()
    if report is None:
        return None

    att_rows = (
        (
            await session.execute(
                select(ReportAttachment).where(
                    ReportAttachment.report_id == report.id,
                    ReportAttachment.application_id == application_id,
                )
            )
        )
        .scalars()
        .all()
    )
    return ReportForAIDTO(
        id=report.id,
        application_id=report.application_id,
        reporter_user_id=report.reporter_user_id,
        title=report.title,
        description=report.description,
        category=report.category,
        steps_to_reproduce=report.steps_to_reproduce,
        device_browser_info=report.device_browser_info,
        attachments=[
            AttachmentForAIDTO(id=a.id, storage_key=a.storage_key, mime_type=a.mime_type)
            for a in att_rows
        ],
    )


async def count_incident_distinct_reporters(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
) -> int:
    """Count distinct reporter_user_id values linked to an incident."""
    result = await session.execute(
        select(func.count(func.distinct(IssueReport.reporter_user_id))).where(
            IssueReport.incident_id == incident_id,
            IssueReport.application_id == application_id,
        )
    )
    return int(result.scalar() or 0)


async def apply_report_ai_state(
    session: AsyncSession,
    report_id: UUID,
    application_id: UUID,
    ai_status: str,
    report_status: str | None = None,
    incident_id: UUID | None = None,
    duplicate_confidence: float | None = None,
    duplicate_review_status: str | None = None,
    embedding: list[float] | None = None,
    ai_error_message: str | None = None,
) -> None:
    """Update AI processing state fields on an application-scoped issue report."""
    result = await session.execute(
        select(IssueReport).where(
            IssueReport.id == report_id,
            IssueReport.application_id == application_id,
        )
    )
    report = result.scalar_one_or_none()
    if report is None:
        return

    report.ai_status = ai_status
    if report_status is not None:
        report.status = report_status
    if incident_id is not None:
        report.incident_id = incident_id
    if duplicate_confidence is not None:
        report.duplicate_confidence = duplicate_confidence
    if duplicate_review_status is not None:
        report.duplicate_review_status = duplicate_review_status
    if embedding is not None:
        report.embedding = embedding
    if ai_error_message is not None:
        report.ai_error_message = ai_error_message[:1000]


def _to_dashboard_dto(
    report: IssueReport,
    attachments: list[ReportAttachment],
    followups: list[ReportFollowup],
) -> ReportForDashboardDTO:
    emb = [float(v) for v in report.embedding] if report.embedding is not None else None
    return ReportForDashboardDTO(
        id=report.id,
        application_id=report.application_id,
        incident_id=report.incident_id,
        reporter_user_id=report.reporter_user_id,
        tracking_ref=report.tracking_ref,
        title=report.title,
        description=report.description,
        category=report.category,
        steps_to_reproduce=report.steps_to_reproduce,
        device_browser_info=report.device_browser_info,
        ai_status=report.ai_status,
        duplicate_confidence=report.duplicate_confidence,
        duplicate_review_status=report.duplicate_review_status,
        status=report.status,
        embedding=emb,
        attachments=[
            AttachmentForAIDTO(id=a.id, storage_key=a.storage_key, mime_type=a.mime_type)
            for a in attachments
        ],
        followups=[
            FollowupForDashboardDTO(
                id=f.id,
                author_user_id=f.author_user_id,
                author_role=f.author_role,
                message=f.message,
                is_public=f.is_public,
                created_at=f.created_at,
            )
            for f in followups
        ],
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


async def fetch_app_report_counts(
    session: AsyncSession,
    application_id: UUID,
) -> tuple[int, int]:
    """Count total reports and reports needing duplicate review for an app."""
    total = int(
        (
            await session.execute(
                select(func.count())
                .select_from(IssueReport)
                .where(IssueReport.application_id == application_id)
            )
        ).scalar()
        or 0
    )
    needs_review = int(
        (
            await session.execute(
                select(func.count())
                .select_from(IssueReport)
                .where(
                    IssueReport.application_id == application_id,
                    IssueReport.duplicate_review_status == "needs_review",
                )
            )
        ).scalar()
        or 0
    )
    return total, needs_review


async def fetch_incident_ids_needing_review(
    session: AsyncSession,
    application_id: UUID,
) -> set[UUID]:
    """Return set of incident_ids with at least one report needing duplicate review."""
    rows = (
        await session.execute(
            select(IssueReport.incident_id).where(
                IssueReport.application_id == application_id,
                IssueReport.duplicate_review_status == "needs_review",
                IssueReport.incident_id.is_not(None),
            )
        )
    ).all()
    return {row[0] for row in rows if row[0] is not None}


async def fetch_reports_for_incident(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
) -> list[ReportForDashboardDTO]:
    """Load all reports, attachments, and followups for an app-scoped incident."""
    reports = (
        (
            await session.execute(
                select(IssueReport)
                .where(
                    IssueReport.incident_id == incident_id,
                    IssueReport.application_id == application_id,
                )
                .order_by(IssueReport.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    if not reports:
        return []

    report_ids = [r.id for r in reports]
    atts = (
        (
            await session.execute(
                select(ReportAttachment).where(
                    ReportAttachment.application_id == application_id,
                    ReportAttachment.report_id.in_(report_ids),
                )
            )
        )
        .scalars()
        .all()
    )
    followups = (
        (
            await session.execute(
                select(ReportFollowup)
                .where(
                    ReportFollowup.application_id == application_id,
                    ReportFollowup.report_id.in_(report_ids),
                )
                .order_by(ReportFollowup.created_at.asc())
            )
        )
        .scalars()
        .all()
    )

    atts_by_rep: dict[UUID, list[ReportAttachment]] = {}
    for a in atts:
        atts_by_rep.setdefault(a.report_id, []).append(a)

    fus_by_rep: dict[UUID, list[ReportFollowup]] = {}
    for f in followups:
        fus_by_rep.setdefault(f.report_id, []).append(f)

    return [
        _to_dashboard_dto(r, atts_by_rep.get(r.id, []), fus_by_rep.get(r.id, [])) for r in reports
    ]


async def fetch_app_attachment_bytes(
    session: AsyncSession,
    application_id: UUID,
    attachment_id: UUID,
    storage: StorageService,
) -> tuple[bytes, str]:
    """Fetch attachment bytes strictly scoped by application_id."""
    result = await session.execute(
        select(ReportAttachment).where(
            ReportAttachment.id == attachment_id,
            ReportAttachment.application_id == application_id,
        )
    )
    attachment = result.scalar_one_or_none()
    if attachment is None:
        raise AppError(
            code="ATTACHMENT_NOT_FOUND",
            message="Attachment not found for this application.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    data = await storage.read_bytes(attachment.storage_key)
    return data, attachment.mime_type


async def update_reports_status_for_incident(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
    new_status: str,
) -> None:
    """Update status on all reports linked to an app-scoped incident."""
    reports = (
        (
            await session.execute(
                select(IssueReport).where(
                    IssueReport.incident_id == incident_id,
                    IssueReport.application_id == application_id,
                )
            )
        )
        .scalars()
        .all()
    )
    for report in reports:
        report.status = new_status


async def append_developer_note_to_incident(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
    author_user_id: UUID,
    message: str,
    is_public: bool,
) -> int:
    """Append a developer update/note to linked reports in an incident."""
    reports = (
        (
            await session.execute(
                select(IssueReport).where(
                    IssueReport.incident_id == incident_id,
                    IssueReport.application_id == application_id,
                )
            )
        )
        .scalars()
        .all()
    )
    target_reports = reports if is_public else reports[:1]
    for report in target_reports:
        session.add(
            ReportFollowup(
                report_id=report.id,
                application_id=application_id,
                author_user_id=author_user_id,
                author_role="developer",
                message=message.strip(),
                is_public=is_public,
            )
        )
    return len(target_reports)


async def fetch_report_by_id_for_app(
    session: AsyncSession,
    report_id: UUID,
    application_id: UUID,
) -> ReportForDashboardDTO | None:
    """Load a single report scoped by application_id."""
    result = await session.execute(
        select(IssueReport).where(
            IssueReport.id == report_id,
            IssueReport.application_id == application_id,
        )
    )
    report = result.scalar_one_or_none()
    if report is None:
        return None
    return _to_dashboard_dto(report, [], [])


async def move_report_to_incident(
    session: AsyncSession,
    report_id: UUID,
    application_id: UUID,
    new_incident_id: UUID,
    new_review_status: str,
) -> None:
    """Reassign a report to a different incident within the same application."""
    result = await session.execute(
        select(IssueReport).where(
            IssueReport.id == report_id,
            IssueReport.application_id == application_id,
        )
    )
    report = result.scalar_one_or_none()
    if report is None:
        raise AppError(
            code="REPORT_NOT_FOUND",
            message="Report not found for this application.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    report.incident_id = new_incident_id
    report.duplicate_review_status = new_review_status


async def fetch_incident_embeddings_and_reporters(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
) -> tuple[list[list[float]], int]:
    """Return embeddings and distinct reporter count for recalculating an incident."""
    reports = (
        (
            await session.execute(
                select(IssueReport).where(
                    IssueReport.incident_id == incident_id,
                    IssueReport.application_id == application_id,
                )
            )
        )
        .scalars()
        .all()
    )
    embeddings = [[float(v) for v in r.embedding] for r in reports if r.embedding is not None]
    distinct_reporters = len({r.reporter_user_id for r in reports})
    return embeddings, distinct_reporters


def _compute_hunter_tier(total_reports: int, resolved_reports: int) -> tuple[int, str]:
    points = resolved_reports * 10 + total_reports * 2
    if points >= 30:
        return points, "Gold Guardian"
    if points >= 10:
        return points, "Silver Sentinel"
    return points, "Bronze Scout"


async def get_ecosystem_directory(session: AsyncSession) -> DirectoryResponse:
    """Build public active app health cards, live pulse feed, and top bug-hunter stats."""
    apps = await list_active_directory_apps(session, limit=50)
    if not apps:
        return DirectoryResponse(
            summary=EcosystemSummary(active_apps=0, total_reports=0, total_resolved_incidents=0),
            apps=[],
            top_bug_hunters=[],
            live_pulse=[],
        )

    app_ids = [app.id for app in apps]
    app_by_id = {app.id: app for app in apps}
    reports = (
        (await session.execute(select(IssueReport).where(IssueReport.application_id.in_(app_ids))))
        .scalars()
        .all()
    )
    inc_stats = await get_directory_incident_stats(session, app_ids)
    health_map, pulse_dtos = await get_directory_health_and_pulse(session, app_ids, limit=6)

    reports_per_app: dict[UUID, int] = {}
    hunter_totals: dict[UUID, list[int]] = {}
    for rep in reports:
        reports_per_app[rep.application_id] = reports_per_app.get(rep.application_id, 0) + 1
        pair = hunter_totals.setdefault(rep.reporter_user_id, [0, 0])
        pair[0] += 1
        if rep.status in ("resolved", "verified", "closed"):
            pair[1] += 1

    app_cards: list[DirectoryAppCard] = []
    total_resolved = 0
    for app in apps:
        open_cnt, resolved_cnt = inc_stats.get(app.id, (0, 0))
        total_resolved += resolved_cnt
        total_inc = open_cnt + resolved_cnt
        rate = round((resolved_cnt / total_inc) * 100) if total_inc > 0 else 0
        app_cards.append(
            DirectoryAppCard(
                id=app.id,
                name=app.name,
                description=app.description,
                reporting_slug=app.reporting_slug,
                pi_app_url=app.pi_app_url,
                plan=app.plan,
                is_claimed=app.is_claimed,
                health_status=health_map.get(app.id, "operational"),
                total_reports=reports_per_app.get(app.id, 0),
                open_incidents=open_cnt,
                resolved_incidents=resolved_cnt,
                resolution_rate_pct=rate,
            )
        )

    app_cards.sort(key=lambda c: (c.plan == "pro", c.total_reports), reverse=True)

    user_map = await lookup_users_by_ids(session, list(hunter_totals.keys()))
    hunters: list[BugHunterEntry] = []
    for uid, pair in hunter_totals.items():
        if uid not in user_map:
            continue
        points, rank_badge = _compute_hunter_tier(pair[0], pair[1])
        hunters.append(
            BugHunterEntry(
                pi_username=user_map[uid].pi_username,
                total_reports=pair[0],
                resolved_reports=pair[1],
                points=points,
                rank_badge=rank_badge,
            )
        )
    hunters.sort(key=lambda h: (h.points, h.resolved_reports, h.total_reports), reverse=True)

    live_pulse: list[EcosystemPulseEvent] = []
    for dto in pulse_dtos:
        matched_app = app_by_id.get(dto.application_id)
        if matched_app is None:
            continue
        live_pulse.append(
            EcosystemPulseEvent(
                incident_id=dto.incident_id,
                application_name=matched_app.name,
                reporting_slug=matched_app.reporting_slug,
                title=dto.title,
                category=dto.category,
                severity=dto.severity,
                status=dto.status,
                estimated_affected_users=dto.estimated_affected_users,
                updated_at=dto.updated_at,
            )
        )

    return DirectoryResponse(
        summary=EcosystemSummary(
            active_apps=len(app_cards),
            total_reports=len(reports),
            total_resolved_incidents=total_resolved,
        ),
        apps=app_cards,
        top_bug_hunters=hunters[:5],
        live_pulse=live_pulse,
    )


async def get_app_pulse_board(
    session: AsyncSession,
    reporting_slug: str,
    viewer_user_id: UUID | None = None,
) -> AppPulseResponse:
    """Return an active Pi app's live DownDetector status and public incident list."""
    app_meta = await get_portal_app_metadata(session, reporting_slug)
    health_status, open_cnt, resolved_cnt, pulse_items = await get_app_public_pulse(
        session,
        app_meta.application_id,
        viewer_user_id=viewer_user_id,
        limit=10,
    )
    total_inc = open_cnt + resolved_cnt
    rate = round((resolved_cnt / total_inc) * 100) if total_inc > 0 else 100
    return AppPulseResponse(
        application_id=app_meta.application_id,
        application_name=app_meta.name,
        description=app_meta.description,
        reporting_slug=app_meta.reporting_slug,
        is_claimed=app_meta.is_claimed,
        health_status=health_status,
        open_incidents_count=open_cnt,
        resolved_incidents_count=resolved_cnt,
        resolution_rate_pct=rate,
        incidents=[
            PublicPulseIncidentPublic(
                id=item.id,
                title=item.title,
                category=item.category,
                severity=item.severity,
                status=item.status,
                report_count=item.report_count,
                estimated_affected_users=item.estimated_affected_users,
                updated_at=item.updated_at,
                viewer_has_voted=item.viewer_has_voted,
            )
            for item in pulse_items
        ],
    )


async def vote_portal_incident_me_too(
    session: AsyncSession,
    reporting_slug: str,
    incident_id: UUID,
    user_id: UUID,
) -> MeTooVoteResponse:
    """Verify portal app and idempotently record a Pioneer's 'Me Too (+1)' confirmation."""
    app_meta = await get_portal_app_metadata(session, reporting_slug)
    result = await cast_incident_me_too_vote(
        session=session,
        application_id=app_meta.application_id,
        incident_id=incident_id,
        user_id=user_id,
    )
    return MeTooVoteResponse(
        incident_id=result.incident_id,
        estimated_affected_users=result.estimated_affected_users,
        already_voted=result.already_voted,
    )
