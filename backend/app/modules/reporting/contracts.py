"""reporting.contracts: Domain events and public DTOs exposed by reporting."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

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
