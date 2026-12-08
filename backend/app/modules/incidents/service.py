"""incidents.service: Domain business logic for grouped incidents."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.incidents.contracts import IncidentTrackingSummaryDTO
from app.modules.incidents.models import Incident


async def fetch_incident_tracking_summary(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
) -> IncidentTrackingSummaryDTO | None:
    """Fetch public incident summary scoped explicitly by application_id."""
    result = await session.execute(
        select(Incident).where(
            Incident.id == incident_id,
            Incident.application_id == application_id,
        )
    )
    incident = result.scalar_one_or_none()
    if incident is None:
        return None
    return IncidentTrackingSummaryDTO(
        id=incident.id,
        status=incident.status,
        severity=incident.severity,
        resolution_notes=incident.resolution_notes,
    )
