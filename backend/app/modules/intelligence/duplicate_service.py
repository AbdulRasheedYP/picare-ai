"""intelligence.duplicate_service: Semantic duplicate thresholds and incident grouping."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.incidents.contracts import (
    create_new_incident_from_report,
    find_similar_open_incidents,
    link_report_to_existing_incident,
)
from app.modules.intelligence.schemas import ExtractionResult
from app.modules.reporting.contracts import count_distinct_reporters_for_incident

AUTO_LINK_THRESHOLD = 0.86
REVIEW_THRESHOLD = 0.72

DuplicateReviewDecision = Literal["auto_linked", "needs_review", "none"]


@dataclass(frozen=True, slots=True)
class DuplicateMatchResult:
    """Outcome of matching an incoming report against open incidents in the same app."""

    incident_id: UUID
    report_count: int
    estimated_affected_users: int
    similarity: float | None
    review_status: DuplicateReviewDecision


def classify_similarity(score: float) -> DuplicateReviewDecision:
    """Classify cosine similarity score into auto_linked, needs_review, or none."""
    if score >= AUTO_LINK_THRESHOLD:
        return "auto_linked"
    if score >= REVIEW_THRESHOLD:
        return "needs_review"
    return "none"


async def match_or_create_incident(
    session: AsyncSession,
    application_id: UUID,
    report_title: str,
    extraction: ExtractionResult,
    embedding: list[float],
) -> DuplicateMatchResult:
    """Find semantically similar incidents in the same app and link or create."""
    candidates = await find_similar_open_incidents(
        session=session,
        application_id=application_id,
        query_embedding=embedding,
        limit=5,
    )

    if candidates:
        top = candidates[0]
        decision = classify_similarity(top.similarity)
        if decision in ("auto_linked", "needs_review"):
            distinct_reporters = await count_distinct_reporters_for_incident(
                session=session,
                incident_id=top.id,
                application_id=application_id,
            )
            linked = await link_report_to_existing_incident(
                session=session,
                incident_id=top.id,
                application_id=application_id,
                new_embedding=embedding,
                affected_users_count=max(distinct_reporters + 1, top.estimated_affected_users),
                recommended_severity=extraction.recommended_severity,
            )
            return DuplicateMatchResult(
                incident_id=linked.incident_id,
                report_count=linked.report_count,
                estimated_affected_users=linked.estimated_affected_users,
                similarity=top.similarity,
                review_status=decision,
            )

    created = await create_new_incident_from_report(
        session=session,
        application_id=application_id,
        title=report_title,
        summary=extraction.structured_summary,
        category=extraction.classified_category,
        severity=extraction.recommended_severity,
        centroid_embedding=embedding,
        status_value="under_review",
    )
    return DuplicateMatchResult(
        incident_id=created.incident_id,
        report_count=created.report_count,
        estimated_affected_users=created.estimated_affected_users,
        similarity=candidates[0].similarity if candidates else None,
        review_status="none",
    )
