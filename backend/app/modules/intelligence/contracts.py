"""intelligence.contracts: Public DTOs and read interfaces exposed by intelligence."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True, slots=True)
class AIInvestigationDTO:
    """Read-only AI investigation snapshot for Developer Dashboard views."""

    id: UUID
    report_id: UUID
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


async def get_investigations_by_report_ids(
    session: AsyncSession,
    report_ids: list[UUID],
    application_id: UUID,
) -> dict[UUID, AIInvestigationDTO]:
    """Fetch AI investigations for a batch of reports scoped strictly to application_id."""
    from app.modules.intelligence.service import fetch_investigations_by_report_ids

    return await fetch_investigations_by_report_ids(session, report_ids, application_id)
