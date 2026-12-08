"""reporting.schemas: Pydantic v2 request and response schemas for portal & tracking."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ReportCategory = Literal[
    "crash",
    "payment",
    "auth",
    "performance",
    "ui_ux",
    "integration",
    "other",
]


class PortalAppPublic(BaseModel):
    """Minimal public application metadata rendered by /report/:slug."""

    application_id: UUID
    name: str
    description: str
    reporting_slug: str
    is_active: bool
    is_claimed: bool = True
    allowed_categories: list[str] = Field(default_factory=list)


class ReportSubmitResponse(BaseModel):
    """Immediate confirmation returned upon customer report submission."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tracking_ref: str
    status: str
    ai_status: str
    created_at: datetime


class PaginationMeta(BaseModel):
    """Standard pagination metadata matching docs/02-api-specification.md."""

    page: int
    page_size: int
    total_items: int
    total_pages: int


class MyReportSummary(BaseModel):
    """Compact summary item returned by GET /api/v1/reports/my."""

    id: UUID
    tracking_ref: str
    application_id: UUID
    application_name: str
    title: str
    category: str
    status: str
    ai_status: str
    created_at: datetime
    updated_at: datetime


class MyReportsResponse(BaseModel):
    """Paginated list of reports submitted by the authenticated Pioneer."""

    items: list[MyReportSummary]
    pagination: PaginationMeta


class AttachmentLinkPublic(BaseModel):
    """Authorized attachment reference for customer tracking view."""

    id: UUID
    url: str
    mime_type: str


class FollowupPublic(BaseModel):
    """Public update or reporter follow-up message."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    author_role: str
    message: str
    created_at: datetime


class IncidentTrackingSummary(BaseModel):
    """Public summary of the linked incident visible to the reporter."""

    status: str
    severity: str
    resolution_notes: str | None = None


class TrackedReportDetail(BaseModel):
    """Detailed customer issue tracking response for GET /reports/track/{ref}."""

    tracking_ref: str
    application_name: str
    title: str
    description: str
    category: str
    steps_to_reproduce: str | None
    status: str
    ai_status: str
    incident_summary: IncidentTrackingSummary | None
    attachments: list[AttachmentLinkPublic]
    followups: list[FollowupPublic]
    created_at: datetime
    updated_at: datetime


class FollowupCreateRequest(BaseModel):
    """Payload for Pioneer follow-up comments or resolution confirmation."""

    message: str = Field(min_length=1, max_length=3000)
    confirm_resolved: bool = False


class DirectoryAppCard(BaseModel):
    """Public reliability card for an active Pi application in /portal/directory."""

    id: UUID
    name: str
    description: str
    reporting_slug: str
    pi_app_url: str | None
    plan: str
    is_claimed: bool = True
    health_status: str = "operational"
    total_reports: int
    open_incidents: int
    resolved_incidents: int
    resolution_rate_pct: int


class BugHunterEntry(BaseModel):
    """Top contributing Pioneer ranked by helpful bug reports."""

    pi_username: str
    total_reports: int
    resolved_reports: int
    points: int = 0
    rank_badge: str = "Bronze Scout"


class EcosystemPulseEvent(BaseModel):
    """Recent ecosystem-wide public reliability update shown on /directory."""

    incident_id: UUID
    application_name: str
    reporting_slug: str
    title: str
    category: str
    severity: str
    status: str
    estimated_affected_users: int
    updated_at: datetime


class EcosystemSummary(BaseModel):
    """Platform-wide public metrics shown on /directory."""

    active_apps: int
    total_reports: int
    total_resolved_incidents: int


class DirectoryResponse(BaseModel):
    """Public Ecosystem Health Directory payload for GET /api/v1/portal/directory."""

    summary: EcosystemSummary
    apps: list[DirectoryAppCard]
    top_bug_hunters: list[BugHunterEntry]
    live_pulse: list[EcosystemPulseEvent] = Field(default_factory=list)


class PublicPulseIncidentPublic(BaseModel):
    """Public-safe incident card displayed on an app's DownDetector / Pulse board."""

    id: UUID
    title: str
    category: str
    severity: str
    status: str
    report_count: int
    estimated_affected_users: int
    updated_at: datetime
    viewer_has_voted: bool = False


class AppPulseResponse(BaseModel):
    """Live reliability & known-issues payload for GET /api/v1/portal/{slug}/pulse."""

    application_id: UUID
    application_name: str
    description: str
    reporting_slug: str
    is_claimed: bool = True
    health_status: str
    open_incidents_count: int
    resolved_incidents_count: int
    resolution_rate_pct: int
    incidents: list[PublicPulseIncidentPublic]


class MeTooVoteResponse(BaseModel):
    """Result of confirming 'I have this bug too (+1)' on a public incident."""

    incident_id: UUID
    estimated_affected_users: int
    already_voted: bool
