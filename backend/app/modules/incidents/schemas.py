"""incidents.schemas: Pydantic v2 schemas for Developer Dashboard and incident management."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

IncidentStatus = Literal[
    "reported",
    "analysing",
    "under_review",
    "in_progress",
    "resolved",
    "verified",
    "closed",
]
IncidentSeverity = Literal["critical", "high", "medium", "low"]
IncidentCategory = Literal[
    "crash",
    "payment",
    "auth",
    "performance",
    "ui_ux",
    "integration",
    "other",
]
DuplicateDecisionType = Literal["confirm", "merge_into", "split_new"]


class DashboardMetrics(BaseModel):
    """Summary reliability KPIs for a single registered application."""

    total_reports: int
    open_incidents: int
    critical_high_incidents: int
    recurring_incidents: int
    needs_duplicate_review: int
    total_estimated_affected_users: int


class IncidentSummaryPublic(BaseModel):
    """Incident card/row representation for dashboard and filtered lists."""

    id: UUID
    application_id: UUID
    title: str
    summary: str
    category: str
    severity: str
    severity_overridden: bool
    status: str
    report_count: int
    estimated_affected_users: int
    needs_duplicate_review: bool = False
    assigned_to_user_id: UUID | None
    actual_cause: str | None
    resolution_notes: str | None
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DashboardResponse(BaseModel):
    """Developer Dashboard overview payload for GET /apps/{app_id}/dashboard."""

    application_id: UUID
    metrics: DashboardMetrics
    by_category: dict[str, int]
    recent_incidents: list[IncidentSummaryPublic]


class PaginationInfo(BaseModel):
    """Standard pagination metadata."""

    page: int
    page_size: int
    total_items: int
    total_pages: int


class IncidentsListResponse(BaseModel):
    """Paginated filtered list of incidents for GET /apps/{app_id}/incidents."""

    items: list[IncidentSummaryPublic]
    pagination: PaginationInfo


class DashboardAttachmentPublic(BaseModel):
    """Authorized screenshot link for app team members."""

    id: UUID
    url: str
    mime_type: str


class DashboardFollowupPublic(BaseModel):
    """Public or internal note on a linked report."""

    id: UUID
    author_user_id: UUID
    author_role: str
    message: str
    is_public: bool
    created_at: datetime


class DashboardAIInvestigationPublic(BaseModel):
    """AI investigation snapshot displayed in Incident Workspace."""

    id: UUID
    structured_summary: str
    confirmed_facts: list[str]
    missing_information: list[str]
    ai_hypotheses: list[dict[str, Any]]
    recommended_severity: str
    severity_reasoning: str
    debugging_steps: list[str]
    potential_solutions: list[str]
    verification_checklist: list[str]
    model_name: str
    prompt_version: str
    created_at: datetime


class DashboardReportDetail(BaseModel):
    """Linked customer report with attachments, followups, and AI investigation."""

    id: UUID
    tracking_ref: str
    reporter_user_id: UUID
    title: str
    description: str
    category: str
    steps_to_reproduce: str | None
    device_browser_info: dict[str, Any] | None
    ai_status: str
    duplicate_confidence: float | None
    duplicate_review_status: str
    status: str
    attachments: list[DashboardAttachmentPublic]
    followups: list[DashboardFollowupPublic]
    ai_investigation: DashboardAIInvestigationPublic | None
    created_at: datetime


class IncidentDetailResponse(BaseModel):
    """Full incident workspace payload for GET /apps/{app_id}/incidents/{incident_id}."""

    incident: IncidentSummaryPublic
    reports: list[DashboardReportDetail]


class IncidentUpdateRequest(BaseModel):
    """Developer update payload for status, severity, assignment, and resolution."""

    status: IncidentStatus | None = None
    severity: IncidentSeverity | None = None
    assigned_to_user_id: UUID | None = None
    actual_cause: str | None = Field(default=None, max_length=5000)
    resolution_notes: str | None = Field(default=None, max_length=5000)
    notify_reporters: bool = False


class IncidentNoteRequest(BaseModel):
    """Developer internal note or public customer status update."""

    message: str = Field(min_length=1, max_length=4000)
    is_public: bool = False


class IncidentNoteResponse(BaseModel):
    """Result of publishing a developer note/update."""

    incident_id: UUID
    reports_updated: int
    is_public: bool


class DuplicateDecisionRequest(BaseModel):
    """Developer resolution for an uncertain or incorrect duplicate grouping."""

    decision: DuplicateDecisionType
    target_incident_id: UUID | None = None


class DuplicateDecisionResponse(BaseModel):
    """Outcome of a duplicate confirmation, merge, or split action."""

    report_id: UUID
    incident_id: UUID
    duplicate_review_status: str
