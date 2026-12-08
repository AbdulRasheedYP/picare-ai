"""incidents.service: Domain business logic for grouped incidents and pgvector search."""

import math
from typing import cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.incidents.contracts import (
    IncidentCandidateDTO,
    IncidentTrackingSummaryDTO,
    LinkedIncidentResultDTO,
)
from app.modules.incidents.models import Incident

SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}


def normalize_vector(vec: list[float]) -> list[float]:
    """Return L2-normalized vector (or input copy if zero norm)."""
    norm = math.sqrt(sum(x * x for x in vec))
    if norm <= 0.0:
        return list(vec)
    return [x / norm for x in vec]


def compute_running_centroid(
    existing_centroid: list[float] | None,
    existing_count: int,
    new_embedding: list[float],
) -> list[float]:
    """Compute normalized running mean centroid: normalize((n * c_old + e_new) / (n + 1))."""
    if (
        existing_centroid is None
        or existing_count <= 0
        or len(existing_centroid) != len(new_embedding)
    ):
        return normalize_vector(new_embedding)
    n = float(existing_count)
    averaged = [
        (n * c_old + e_new) / (n + 1.0)
        for c_old, e_new in zip(existing_centroid, new_embedding, strict=True)
    ]
    return normalize_vector(averaged)


def compute_escalated_severity(
    current_severity: str,
    recommended_severity: str,
    affected_users_count: int,
    severity_overridden: bool,
) -> str:
    """Escalate incident severity based on new report severity and affected user count."""
    if severity_overridden:
        return current_severity

    best = current_severity
    if SEVERITY_ORDER.get(recommended_severity, 0) > SEVERITY_ORDER.get(best, 0):
        best = recommended_severity

    if affected_users_count >= 15 and SEVERITY_ORDER.get(best, 0) < SEVERITY_ORDER["critical"]:
        return "critical"
    if affected_users_count >= 5 and SEVERITY_ORDER.get(best, 0) < SEVERITY_ORDER["high"]:
        return "high"
    return best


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


async def search_similar_open_incidents(
    session: AsyncSession,
    application_id: UUID,
    query_embedding: list[float],
    limit: int = 5,
) -> list[IncidentCandidateDTO]:
    """Query pgvector cosine similarity strictly scoped to application_id."""
    distance_expr = Incident.centroid_embedding.cosine_distance(query_embedding)
    stmt = (
        select(Incident, (1.0 - distance_expr).label("similarity"))
        .where(
            Incident.application_id == application_id,
            Incident.status != "closed",
            Incident.centroid_embedding.is_not(None),
        )
        .order_by(distance_expr)
        .limit(limit)
    )
    rows = cast(list[tuple[Incident, float]], (await session.execute(stmt)).all())
    candidates: list[IncidentCandidateDTO] = []
    for incident, similarity in rows:
        sim_score = max(0.0, min(1.0, float(similarity)))
        candidates.append(
            IncidentCandidateDTO(
                id=incident.id,
                title=incident.title,
                summary=incident.summary,
                category=incident.category,
                severity=incident.severity,
                status=incident.status,
                report_count=incident.report_count,
                estimated_affected_users=incident.estimated_affected_users,
                similarity=sim_score,
            )
        )
    return candidates


async def apply_link_to_existing_incident(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
    new_embedding: list[float],
    affected_users_count: int,
    recommended_severity: str,
) -> LinkedIncidentResultDTO:
    """Update matched incident counts, centroid embedding, and impact severity."""
    result = await session.execute(
        select(Incident).where(
            Incident.id == incident_id,
            Incident.application_id == application_id,
        )
    )
    incident = result.scalar_one()

    old_count = incident.report_count
    old_centroid = (
        [float(v) for v in incident.centroid_embedding]
        if incident.centroid_embedding is not None
        else None
    )
    incident.centroid_embedding = compute_running_centroid(old_centroid, old_count, new_embedding)
    incident.report_count = old_count + 1
    incident.estimated_affected_users = max(incident.estimated_affected_users, affected_users_count)
    incident.severity = compute_escalated_severity(
        current_severity=incident.severity,
        recommended_severity=recommended_severity,
        affected_users_count=incident.estimated_affected_users,
        severity_overridden=incident.severity_overridden,
    )

    return LinkedIncidentResultDTO(
        incident_id=incident.id,
        report_count=incident.report_count,
        estimated_affected_users=incident.estimated_affected_users,
    )


async def insert_new_incident(
    session: AsyncSession,
    application_id: UUID,
    title: str,
    summary: str,
    category: str,
    severity: str,
    centroid_embedding: list[float] | None,
    status_value: str = "under_review",
) -> LinkedIncidentResultDTO:
    """Create a new application-scoped Incident."""
    normalized_vec = normalize_vector(centroid_embedding) if centroid_embedding else None
    incident = Incident(
        application_id=application_id,
        title=title[:255],
        summary=summary,
        category=category,
        severity=severity,
        status=status_value,
        report_count=1,
        estimated_affected_users=1,
        centroid_embedding=normalized_vec,
    )
    session.add(incident)
    await session.flush()
    return LinkedIncidentResultDTO(
        incident_id=incident.id,
        report_count=incident.report_count,
        estimated_affected_users=incident.estimated_affected_users,
    )
