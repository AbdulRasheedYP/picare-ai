"""incidents.contracts: Public DTOs and cross-module helpers exposed by incidents."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True, slots=True)
class IncidentTrackingSummaryDTO:
    """Public incident summary visible to reporting customers on /track/:ref."""

    id: UUID
    status: str
    severity: str
    resolution_notes: str | None


async def get_incident_tracking_summary(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
) -> IncidentTrackingSummaryDTO | None:
    """Load an application-isolated public summary of a linked incident."""
    from app.modules.incidents.service import fetch_incident_tracking_summary

    return await fetch_incident_tracking_summary(session, incident_id, application_id)
