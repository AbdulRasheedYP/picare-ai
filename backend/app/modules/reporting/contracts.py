"""reporting.contracts: Domain events and public DTOs exposed by reporting."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.events import DomainEvent


@dataclass(frozen=True, slots=True)
class ReportSubmittedEvent(DomainEvent):
    """Emitted after an issue report commits so intelligence can analyze it."""

    report_id: UUID
    application_id: UUID


@dataclass(frozen=True, slots=True)
class AttachmentForAIDTO:
    """Attachment metadata passed to the AI pipeline."""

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
