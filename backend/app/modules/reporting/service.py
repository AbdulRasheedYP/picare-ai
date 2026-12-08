"""reporting.service: Customer Reporting Portal submission and media persistence."""

import json
from datetime import UTC, datetime
from secrets import randbelow
from typing import Any
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reporting.contracts import ReportSubmittedEvent
from app.modules.reporting.media import build_attachment_storage_key, validate_and_sanitize_image
from app.modules.reporting.models import IssueReport, ReportAttachment
from app.modules.reporting.schemas import PortalAppPublic, ReportSubmitResponse
from app.modules.tenancy.contracts import PublicPortalAppDTO, get_app_by_slug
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
