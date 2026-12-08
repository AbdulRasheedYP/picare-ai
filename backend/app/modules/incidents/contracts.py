"""incidents.contracts: Public DTOs and cross-module helpers exposed by incidents."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True, slots=True)
class IncidentTrackingSummaryDTO:
    """Public incident summary visible to reporting customers on /track/:ref."""

    id: UUID
    status: str
    severity: str
    resolution_notes: str | None


@dataclass(frozen=True, slots=True)
class IncidentCandidateDTO:
    """Candidate open incident returned from app-scoped pgvector similarity search."""

    id: UUID
    title: str
    summary: str
    category: str
    severity: str
    status: str
    report_count: int
    estimated_affected_users: int
    similarity: float


@dataclass(frozen=True, slots=True)
class LinkedIncidentResultDTO:
    """Outcome of creating or linking an incident from AI duplicate matching."""

    incident_id: UUID
    report_count: int
    estimated_affected_users: int


@dataclass(frozen=True, slots=True)
class PublicPulseIncidentDTO:
    """Safe public summary of an incident shown on the app's DownDetector / Pulse view."""

    id: UUID
    application_id: UUID
    title: str
    category: str
    severity: str
    status: str
    report_count: int
    estimated_affected_users: int
    updated_at: datetime
    viewer_has_voted: bool = False


@dataclass(frozen=True, slots=True)
class EcosystemPulseItemDTO:
    """Recent ecosystem-wide public reliability event across active applications."""

    incident_id: UUID
    application_id: UUID
    title: str
    category: str
    severity: str
    status: str
    estimated_affected_users: int
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class MeTooVoteResultDTO:
    """Outcome of a Pioneer 'I am affected too (+1)' vote on a public incident."""

    incident_id: UUID
    estimated_affected_users: int
    already_voted: bool


async def get_incident_tracking_summary(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
) -> IncidentTrackingSummaryDTO | None:
    """Load an application-isolated public summary of a linked incident."""
    from app.modules.incidents.service import fetch_incident_tracking_summary

    return await fetch_incident_tracking_summary(session, incident_id, application_id)


async def find_similar_open_incidents(
    session: AsyncSession,
    application_id: UUID,
    query_embedding: list[float],
    limit: int = 5,
) -> list[IncidentCandidateDTO]:
    """Query pgvector for semantically similar open incidents in the same app."""
    from app.modules.incidents.service import search_similar_open_incidents

    return await search_similar_open_incidents(session, application_id, query_embedding, limit)


async def link_report_to_existing_incident(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
    new_embedding: list[float],
    affected_users_count: int,
    recommended_severity: str,
) -> LinkedIncidentResultDTO:
    """Link a report to an existing incident, updating centroid, counts, and severity."""
    from app.modules.incidents.service import apply_link_to_existing_incident

    return await apply_link_to_existing_incident(
        session=session,
        incident_id=incident_id,
        application_id=application_id,
        new_embedding=new_embedding,
        affected_users_count=affected_users_count,
        recommended_severity=recommended_severity,
    )


async def create_new_incident_from_report(
    session: AsyncSession,
    application_id: UUID,
    title: str,
    summary: str,
    category: str,
    severity: str,
    centroid_embedding: list[float] | None,
    status_value: str = "under_review",
) -> LinkedIncidentResultDTO:
    """Create a brand-new incident for a non-duplicate report or AI fallback."""
    from app.modules.incidents.service import insert_new_incident

    return await insert_new_incident(
        session=session,
        application_id=application_id,
        title=title,
        summary=summary,
        category=category,
        severity=severity,
        centroid_embedding=centroid_embedding,
        status_value=status_value,
    )


async def get_directory_incident_stats(
    session: AsyncSession,
    app_ids: list[UUID],
) -> dict[UUID, tuple[int, int]]:
    """Return {app_id: (open_count, resolved_count)} strictly filtered to app_ids."""
    from app.modules.incidents.service import fetch_directory_incident_stats

    return await fetch_directory_incident_stats(session, app_ids)


async def get_directory_health_and_pulse(
    session: AsyncSession,
    app_ids: list[UUID],
    limit: int = 8,
) -> tuple[dict[UUID, str], list[EcosystemPulseItemDTO]]:
    """Return per-app health status map and latest public incidents across active apps."""
    from app.modules.incidents.service import fetch_directory_health_and_pulse

    return await fetch_directory_health_and_pulse(session, app_ids, limit=limit)


async def get_app_public_pulse(
    session: AsyncSession,
    application_id: UUID,
    viewer_user_id: UUID | None = None,
    limit: int = 10,
) -> tuple[str, int, int, list[PublicPulseIncidentDTO]]:
    """Return (health_status, open_count, resolved_count, public_incidents) for an app."""
    from app.modules.incidents.service import fetch_app_public_pulse

    return await fetch_app_public_pulse(
        session, application_id, viewer_user_id=viewer_user_id, limit=limit
    )


async def cast_incident_me_too_vote(
    session: AsyncSession,
    application_id: UUID,
    incident_id: UUID,
    user_id: UUID,
) -> MeTooVoteResultDTO:
    """Idempotently record a Pioneer's 'I am affected too (+1)' vote for an app's incident."""
    from app.modules.incidents.service import record_incident_me_too_vote

    return await record_incident_me_too_vote(session, application_id, incident_id, user_id)
