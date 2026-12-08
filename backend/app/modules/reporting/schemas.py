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
    allowed_categories: list[str] = Field(default_factory=list)


class ReportSubmitResponse(BaseModel):
    """Immediate confirmation returned upon customer report submission."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tracking_ref: str
    status: str
    ai_status: str
    created_at: datetime
