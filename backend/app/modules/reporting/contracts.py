"""reporting.contracts: Domain events and public DTOs exposed by reporting."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.events import DomainEvent
from app.shared.storage import StorageService


@dataclass(frozen=True, slots=True)
class ReportSubmittedEvent(DomainEvent):
    """Emitted after an issue report commits so intelligence can analyze it."""

    report_id: UUID
    application_id: UUID


@dataclass(frozen=True, slots=True)
class AttachmentForAIDTO:
    """Attachment metadata passed across modules."""

    id: UUID
    storage_key: str
    mime_type: str


@dataclass(frozen=True, slots=True)
class ReportForAIDTO:
    """Read-only report snapshot exposed to the intelligence module."""

    id: UUID
    application_id: UUID
    reporter_user_id: UUID
    title: str
    description: str
    category: str
    steps_to_reproduce: str | None
    device_browser_info: dict[str, Any] | None
    attachments: list[AttachmentForAIDTO]


@dataclass(frozen=True, slots=True)
class FollowupForDashboardDTO:
    """Follow-up or technical note exposed to authorized app developers."""

    id: UUID
    author_user_id: UUID
    author_role: str
    message: str
    is_public: bool
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ReportForDashboardDTO:
    """Detailed report snapshot exposed to the incidents module."""

    id: UUID
    application_id: UUID
    incident_id: UUID | None
    reporter_user_id: UUID
    tracking_ref: str
    title: str
    description: str
    category: str
    steps_to_reproduce: str | None
    device_browser_info: dict[str, Any] | None
    ai_status: str
    duplicate_confidence: float | None
    duplicate_review_status: str
    status: str
    embedding: list[float] | None
    attachments: list[AttachmentForAIDTO]
    followups: list[FollowupForDashboardDTO]
    created_at: datetime
    updated_at: datetime


async def get_report_for_ai(
    session: AsyncSession,
    report_id: UUID,
    application_id: UUID,
) -> ReportForAIDTO | None:
    """Fetch an application-scoped report snapshot for AI processing."""
    from app.modules.reporting.service import fetch_report_for_ai

    return await fetch_report_for_ai(session, report_id, application_id)


async def count_distinct_reporters_for_incident(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
) -> int:
    """Count distinct affected Pioneer reporters linked to an incident."""
    from app.modules.reporting.service import count_incident_distinct_reporters

    return await count_incident_distinct_reporters(session, incident_id, application_id)


async def update_report_ai_state(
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
    """Update AI processing state and incident linkage on an issue report."""
    from app.modules.reporting.service import apply_report_ai_state

    await apply_report_ai_state(
        session=session,
        report_id=report_id,
        application_id=application_id,
        ai_status=ai_status,
        report_status=report_status,
        incident_id=incident_id,
        duplicate_confidence=duplicate_confidence,
        duplicate_review_status=duplicate_review_status,
        embedding=embedding,
        ai_error_message=ai_error_message,
    )


async def count_app_reports_and_needs_review(
    session: AsyncSession,
    application_id: UUID,
) -> tuple[int, int]:
    """Return (total_reports, needs_duplicate_review_count) for an application."""
    from app.modules.reporting.service import fetch_app_report_counts

    return await fetch_app_report_counts(session, application_id)


async def get_incident_ids_needing_review(
    session: AsyncSession,
    application_id: UUID,
) -> set[UUID]:
    """Return incident IDs that currently have >=1 report flagged needs_review."""
    from app.modules.reporting.service import fetch_incident_ids_needing_review

    return await fetch_incident_ids_needing_review(session, application_id)


async def get_reports_for_incident(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
) -> list[ReportForDashboardDTO]:
    """Fetch all linked reports, attachments, and followups for an incident."""
    from app.modules.reporting.service import fetch_reports_for_incident

    return await fetch_reports_for_incident(session, incident_id, application_id)


async def read_app_attachment_bytes(
    session: AsyncSession,
    application_id: UUID,
    attachment_id: UUID,
    storage: StorageService,
) -> tuple[bytes, str]:
    """Read an attachment scoped strictly by application_id for authorized developers."""
    from app.modules.reporting.service import fetch_app_attachment_bytes

    return await fetch_app_attachment_bytes(session, application_id, attachment_id, storage)


async def sync_incident_reports_status(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
    new_status: str,
) -> None:
    """Synchronize status across all reports linked to an incident."""
    from app.modules.reporting.service import update_reports_status_for_incident

    await update_reports_status_for_incident(session, incident_id, application_id, new_status)


async def publish_developer_note_to_incident_reports(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
    author_user_id: UUID,
    message: str,
    is_public: bool,
) -> int:
    """Attach a developer update or internal note to reports linked to an incident."""
    from app.modules.reporting.service import append_developer_note_to_incident

    return await append_developer_note_to_incident(
        session=session,
        incident_id=incident_id,
        application_id=application_id,
        author_user_id=author_user_id,
        message=message,
        is_public=is_public,
    )


async def get_report_for_duplicate_decision(
    session: AsyncSession,
    report_id: UUID,
    application_id: UUID,
) -> ReportForDashboardDTO | None:
    """Load an application-scoped report for duplicate confirmation/merge/split."""
    from app.modules.reporting.service import fetch_report_by_id_for_app

    return await fetch_report_by_id_for_app(session, report_id, application_id)


async def reassign_report_incident(
    session: AsyncSession,
    report_id: UUID,
    application_id: UUID,
    new_incident_id: UUID,
    new_review_status: str,
) -> None:
    """Move a report to a target incident and update its duplicate review status."""
    from app.modules.reporting.service import move_report_to_incident

    await move_report_to_incident(
        session=session,
        report_id=report_id,
        application_id=application_id,
        new_incident_id=new_incident_id,
        new_review_status=new_review_status,
    )


async def get_incident_embeddings_and_reporters(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
) -> tuple[list[list[float]], int]:
    """Return all non-null embeddings and distinct reporter count for an incident."""
    from app.modules.reporting.service import fetch_incident_embeddings_and_reporters

    return await fetch_incident_embeddings_and_reporters(session, incident_id, application_id)
