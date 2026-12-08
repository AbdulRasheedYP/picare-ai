"""incidents.service: Domain business logic, dashboard queries, resolution, and pgvector search."""

import math
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from fastapi import status
from sqlalchemy import case, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.contracts import AuditEventInput, record_audit_event
from app.modules.incidents.contracts import (
    EcosystemPulseItemDTO,
    IncidentCandidateDTO,
    IncidentTrackingSummaryDTO,
    LinkedIncidentResultDTO,
    MeTooVoteResultDTO,
    PublicPulseIncidentDTO,
)
from app.modules.incidents.models import Incident, IncidentVote
from app.modules.incidents.schemas import (
    DashboardAIInvestigationPublic,
    DashboardAttachmentPublic,
    DashboardFollowupPublic,
    DashboardMetrics,
    DashboardReportDetail,
    DashboardResponse,
    DuplicateDecisionRequest,
    DuplicateDecisionResponse,
    IncidentDetailResponse,
    IncidentNoteRequest,
    IncidentNoteResponse,
    IncidentsListResponse,
    IncidentSummaryPublic,
    IncidentUpdateRequest,
    PaginationInfo,
)
from app.modules.intelligence.contracts import get_investigations_by_report_ids
from app.modules.reporting.contracts import (
    count_app_reports_and_needs_review,
    get_incident_embeddings_and_reporters,
    get_incident_ids_needing_review,
    get_report_for_duplicate_decision,
    get_reports_for_incident,
    publish_developer_note_to_incident_reports,
    reassign_report_incident,
    sync_incident_reports_status,
)
from app.modules.tenancy.contracts import AppContextDTO
from app.shared.config import Settings
from app.shared.errors import AppError

SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}
OPEN_INCIDENT_STATUSES = {"reported", "analysing", "under_review", "in_progress"}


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


def _compute_mean_centroid(embeddings: list[list[float]]) -> list[float] | None:
    if not embeddings:
        return None
    dims = len(embeddings[0])
    summed = [0.0] * dims
    for vec in embeddings:
        if len(vec) != dims:
            continue
        for idx, val in enumerate(vec):
            summed[idx] += val
    count = float(len(embeddings))
    return normalize_vector([s / count for s in summed])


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


def _to_incident_summary(
    inc: Incident,
    review_incident_ids: set[UUID] | None = None,
) -> IncidentSummaryPublic:
    return IncidentSummaryPublic(
        id=inc.id,
        application_id=inc.application_id,
        title=inc.title,
        summary=inc.summary,
        category=inc.category,
        severity=inc.severity,
        severity_overridden=inc.severity_overridden,
        status=inc.status,
        report_count=inc.report_count,
        estimated_affected_users=inc.estimated_affected_users,
        needs_duplicate_review=bool(review_incident_ids and inc.id in review_incident_ids),
        assigned_to_user_id=inc.assigned_to_user_id,
        actual_cause=inc.actual_cause,
        resolution_notes=inc.resolution_notes,
        resolved_at=inc.resolved_at,
        created_at=inc.created_at,
        updated_at=inc.updated_at,
    )


async def _get_app_incident_or_404(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
) -> Incident:
    result = await session.execute(
        select(Incident).where(
            Incident.id == incident_id,
            Incident.application_id == application_id,
        )
    )
    incident = result.scalar_one_or_none()
    if incident is None:
        raise AppError(
            code="INCIDENT_NOT_FOUND",
            message="Incident not found for this application.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return incident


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
    stmt = select(Incident).where(
        Incident.id == incident_id,
        Incident.application_id == application_id,
    )
    incident = (await session.execute(stmt)).scalar_one()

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
        severity_overridden=False,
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


async def get_app_dashboard(
    session: AsyncSession,
    application_id: UUID,
) -> DashboardResponse:
    """Build reliability metrics, category breakdown, and recent incidents for an app."""
    all_incidents = list(
        (
            await session.execute(
                select(Incident)
                .where(Incident.application_id == application_id)
                .order_by(Incident.updated_at.desc())
            )
        )
        .scalars()
        .all()
    )
    total_reports, needs_review_count = await count_app_reports_and_needs_review(
        session, application_id
    )
    review_incident_ids = await get_incident_ids_needing_review(session, application_id)

    open_incidents = [i for i in all_incidents if i.status in OPEN_INCIDENT_STATUSES]
    critical_high = [i for i in open_incidents if i.severity in ("critical", "high")]
    recurring = [i for i in all_incidents if i.report_count > 1]
    affected_sum = sum(i.estimated_affected_users for i in open_incidents)

    by_category: dict[str, int] = {}
    for inc in all_incidents:
        by_category[inc.category] = by_category.get(inc.category, 0) + inc.report_count

    return DashboardResponse(
        application_id=application_id,
        metrics=DashboardMetrics(
            total_reports=total_reports,
            open_incidents=len(open_incidents),
            critical_high_incidents=len(critical_high),
            recurring_incidents=len(recurring),
            needs_duplicate_review=needs_review_count,
            total_estimated_affected_users=affected_sum,
        ),
        by_category=by_category,
        recent_incidents=[
            _to_incident_summary(inc, review_incident_ids) for inc in all_incidents[:10]
        ],
    )


async def list_app_incidents(
    session: AsyncSession,
    application_id: UUID,
    status_csv: str | None = None,
    severity_csv: str | None = None,
    category: str | None = None,
    needs_review: bool | None = None,
    q: str | None = None,
    sort: str = "created_at",
    page: int = 1,
    page_size: int = 20,
) -> IncidentsListResponse:
    """Filter, search, sort, and paginate incidents strictly scoped to application_id."""
    filters: list[Any] = [Incident.application_id == application_id]

    if status_csv:
        statuses = [s.strip() for s in status_csv.split(",") if s.strip()]
        if statuses:
            filters.append(Incident.status.in_(statuses))
    if severity_csv:
        severities = [s.strip() for s in severity_csv.split(",") if s.strip()]
        if severities:
            filters.append(Incident.severity.in_(severities))
    if category:
        filters.append(Incident.category == category.strip())

    review_incident_ids = await get_incident_ids_needing_review(session, application_id)
    if needs_review is True:
        if not review_incident_ids:
            return IncidentsListResponse(
                items=[],
                pagination=PaginationInfo(
                    page=page, page_size=page_size, total_items=0, total_pages=1
                ),
            )
        filters.append(Incident.id.in_(list(review_incident_ids)))

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        filters.append(or_(Incident.title.ilike(pattern), Incident.summary.ilike(pattern)))

    severity_rank = case(
        (Incident.severity == "critical", 4),
        (Incident.severity == "high", 3),
        (Incident.severity == "medium", 2),
        else_=1,
    )
    order_col: Any = Incident.created_at.desc()
    if sort == "severity":
        order_col = severity_rank.desc()
    elif sort == "report_count":
        order_col = Incident.report_count.desc()
    elif sort == "updated_at":
        order_col = Incident.updated_at.desc()

    stmt = select(Incident).where(*filters).order_by(order_col)
    all_matched = list((await session.execute(stmt)).scalars().all())
    total_items = len(all_matched)
    total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1
    start = (page - 1) * page_size
    paged = all_matched[start : start + page_size]

    return IncidentsListResponse(
        items=[_to_incident_summary(inc, review_incident_ids) for inc in paged],
        pagination=PaginationInfo(
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
        ),
    )


async def get_incident_detail(
    session: AsyncSession,
    application_id: UUID,
    incident_id: UUID,
    settings: Settings,
) -> IncidentDetailResponse:
    """Load full incident workspace: incident, linked reports, attachments, and AI analyses."""
    incident = await _get_app_incident_or_404(session, incident_id, application_id)
    review_incident_ids = await get_incident_ids_needing_review(session, application_id)
    report_dtos = await get_reports_for_incident(session, incident.id, application_id)
    investigations = await get_investigations_by_report_ids(
        session, [r.id for r in report_dtos], application_id
    )

    report_items: list[DashboardReportDetail] = []
    for rep in report_dtos:
        inv = investigations.get(rep.id)
        inv_public = (
            DashboardAIInvestigationPublic(
                id=inv.id,
                structured_summary=inv.structured_summary,
                confirmed_facts=inv.confirmed_facts,
                missing_information=inv.missing_information,
                ai_hypotheses=inv.ai_hypotheses,
                recommended_severity=inv.recommended_severity,
                severity_reasoning=inv.severity_reasoning,
                debugging_steps=inv.debugging_steps,
                potential_solutions=inv.potential_solutions,
                verification_checklist=inv.verification_checklist,
                model_name=inv.model_name,
                prompt_version=inv.prompt_version,
                created_at=inv.created_at,
            )
            if inv is not None
            else None
        )

        report_items.append(
            DashboardReportDetail(
                id=rep.id,
                tracking_ref=rep.tracking_ref,
                reporter_user_id=rep.reporter_user_id,
                title=rep.title,
                description=rep.description,
                category=rep.category,
                steps_to_reproduce=rep.steps_to_reproduce,
                device_browser_info=rep.device_browser_info,
                ai_status=rep.ai_status,
                duplicate_confidence=rep.duplicate_confidence,
                duplicate_review_status=rep.duplicate_review_status,
                status=rep.status,
                attachments=[
                    DashboardAttachmentPublic(
                        id=att.id,
                        url=f"{settings.api_v1_prefix}/apps/{application_id}/attachments/{att.id}",
                        mime_type=att.mime_type,
                    )
                    for att in rep.attachments
                ],
                followups=[
                    DashboardFollowupPublic(
                        id=fu.id,
                        author_user_id=fu.author_user_id,
                        author_role=fu.author_role,
                        message=fu.message,
                        is_public=fu.is_public,
                        created_at=fu.created_at,
                    )
                    for fu in rep.followups
                ],
                ai_investigation=inv_public,
                created_at=rep.created_at,
            )
        )

    return IncidentDetailResponse(
        incident=_to_incident_summary(incident, review_incident_ids),
        reports=report_items,
    )


async def update_incident(
    session: AsyncSession,
    ctx: AppContextDTO,
    incident_id: UUID,
    payload: IncidentUpdateRequest,
    caller_user_id: UUID,
) -> IncidentSummaryPublic:
    """Update incident lifecycle status, severity override, cause, or resolution notes."""
    incident = await _get_app_incident_or_404(session, incident_id, ctx.id)
    changes: dict[str, Any] = {}

    if payload.status is not None and payload.status != incident.status:
        changes["old_status"] = incident.status
        changes["new_status"] = payload.status
        incident.status = payload.status
        await sync_incident_reports_status(session, incident.id, ctx.id, payload.status)
        if payload.status in ("resolved", "verified", "closed") and incident.resolved_at is None:
            incident.resolved_at = datetime.now(UTC)

    if payload.severity is not None:
        changes["severity"] = payload.severity
        incident.severity = payload.severity
        incident.severity_overridden = True

    if payload.assigned_to_user_id is not None:
        changes["assigned_to_user_id"] = str(payload.assigned_to_user_id)
        incident.assigned_to_user_id = payload.assigned_to_user_id

    if payload.actual_cause is not None:
        incident.actual_cause = payload.actual_cause.strip() or None
        changes["actual_cause_updated"] = True

    if payload.resolution_notes is not None:
        incident.resolution_notes = payload.resolution_notes.strip() or None
        changes["resolution_notes_updated"] = True

    if payload.notify_reporters and incident.resolution_notes:
        await publish_developer_note_to_incident_reports(
            session=session,
            incident_id=incident.id,
            application_id=ctx.id,
            author_user_id=caller_user_id,
            message=incident.resolution_notes,
            is_public=True,
        )
        changes["notified_reporters"] = True

    action_name = "incident.resolved" if payload.status == "resolved" else "incident.updated"
    await record_audit_event(
        session,
        AuditEventInput(
            organization_id=ctx.organization_id,
            application_id=ctx.id,
            actor_user_id=caller_user_id,
            action=action_name,
            target_type="incident",
            target_id=incident.id,
            metadata=changes,
        ),
    )

    await session.commit()
    await session.refresh(incident)
    review_ids = await get_incident_ids_needing_review(session, ctx.id)
    return _to_incident_summary(incident, review_ids)


async def add_incident_note(
    session: AsyncSession,
    ctx: AppContextDTO,
    incident_id: UUID,
    payload: IncidentNoteRequest,
    caller_user_id: UUID,
) -> IncidentNoteResponse:
    """Publish a public customer update or an internal technical note on an incident."""
    incident = await _get_app_incident_or_404(session, incident_id, ctx.id)
    count = await publish_developer_note_to_incident_reports(
        session=session,
        incident_id=incident.id,
        application_id=ctx.id,
        author_user_id=caller_user_id,
        message=payload.message,
        is_public=payload.is_public,
    )
    await session.commit()
    return IncidentNoteResponse(
        incident_id=incident.id,
        reports_updated=count,
        is_public=payload.is_public,
    )


async def _recalculate_incident_stats(
    session: AsyncSession,
    incident_id: UUID,
    application_id: UUID,
) -> None:
    incident = await _get_app_incident_or_404(session, incident_id, application_id)
    embeddings, distinct_reporters = await get_incident_embeddings_and_reporters(
        session, incident_id, application_id
    )
    reports = await get_reports_for_incident(session, incident_id, application_id)
    incident.report_count = len(reports)
    incident.estimated_affected_users = distinct_reporters
    centroid = _compute_mean_centroid(embeddings)
    if centroid is not None:
        incident.centroid_embedding = centroid


async def resolve_duplicate_decision(
    session: AsyncSession,
    ctx: AppContextDTO,
    report_id: UUID,
    payload: DuplicateDecisionRequest,
    caller_user_id: UUID,
) -> DuplicateDecisionResponse:
    """Confirm, merge, or split a report's incident assignment with audit logging."""
    report = await get_report_for_duplicate_decision(session, report_id, ctx.id)
    if report is None:
        raise AppError(
            code="REPORT_NOT_FOUND",
            message="Report not found for this application.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    old_incident_id = report.incident_id

    if payload.decision == "confirm":
        if old_incident_id is None:
            raise AppError(
                code="NO_INCIDENT_LINKED",
                message="Report is not linked to an incident yet.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        await reassign_report_incident(session, report.id, ctx.id, old_incident_id, "confirmed")
        target_id = old_incident_id
        review_status = "confirmed"
        audit_action = "duplicate.confirmed"
    elif payload.decision == "merge_into":
        if payload.target_incident_id is None:
            raise AppError(
                code="TARGET_INCIDENT_REQUIRED",
                message="target_incident_id is required for merge_into.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        target_inc = await _get_app_incident_or_404(session, payload.target_incident_id, ctx.id)
        await reassign_report_incident(session, report.id, ctx.id, target_inc.id, "confirmed")
        await session.flush()
        await _recalculate_incident_stats(session, target_inc.id, ctx.id)
        if old_incident_id is not None and old_incident_id != target_inc.id:
            await _recalculate_incident_stats(session, old_incident_id, ctx.id)
        target_id = target_inc.id
        review_status = "confirmed"
        audit_action = "duplicate.merged"
    else:
        new_inc = await insert_new_incident(
            session=session,
            application_id=ctx.id,
            title=report.title,
            summary=report.description[:500],
            category=report.category,
            severity="medium",
            centroid_embedding=report.embedding,
            status_value="under_review",
        )
        await reassign_report_incident(session, report.id, ctx.id, new_inc.incident_id, "split")
        await session.flush()
        if old_incident_id is not None:
            await _recalculate_incident_stats(session, old_incident_id, ctx.id)
        target_id = new_inc.incident_id
        review_status = "split"
        audit_action = "duplicate.split"

    await record_audit_event(
        session,
        AuditEventInput(
            organization_id=ctx.organization_id,
            application_id=ctx.id,
            actor_user_id=caller_user_id,
            action=audit_action,
            target_type="issue_report",
            target_id=report.id,
            metadata={
                "old_incident_id": str(old_incident_id) if old_incident_id else None,
                "new_incident_id": str(target_id),
            },
        ),
    )
    await session.commit()

    return DuplicateDecisionResponse(
        report_id=report.id,
        incident_id=target_id,
        duplicate_review_status=review_status,
    )


async def fetch_directory_incident_stats(
    session: AsyncSession,
    app_ids: list[UUID],
) -> dict[UUID, tuple[int, int]]:
    """Aggregate open vs resolved incident counts per active application."""
    if not app_ids:
        return {}
    rows = (
        (await session.execute(select(Incident).where(Incident.application_id.in_(app_ids))))
        .scalars()
        .all()
    )
    counts: dict[UUID, list[int]] = {aid: [0, 0] for aid in app_ids}
    for inc in rows:
        bucket = counts.setdefault(inc.application_id, [0, 0])
        if inc.status in OPEN_INCIDENT_STATUSES:
            bucket[0] += 1
        elif inc.status in ("resolved", "verified", "closed"):
            bucket[1] += 1
    return {aid: (pair[0], pair[1]) for aid, pair in counts.items()}


def _derive_app_health(app_incidents: list[Incident]) -> str:
    open_incidents = [inc for inc in app_incidents if inc.status in OPEN_INCIDENT_STATUSES]
    if any(inc.severity == "critical" for inc in open_incidents):
        return "critical"
    if open_incidents:
        return "degraded"
    return "operational"


async def fetch_directory_health_and_pulse(
    session: AsyncSession,
    app_ids: list[UUID],
    limit: int = 8,
) -> tuple[dict[UUID, str], list[EcosystemPulseItemDTO]]:
    """Compute per-app health status and latest ecosystem incidents across active apps."""
    if not app_ids:
        return {}, []
    rows = list(
        (
            await session.execute(
                select(Incident)
                .where(Incident.application_id.in_(app_ids))
                .order_by(Incident.updated_at.desc())
            )
        )
        .scalars()
        .all()
    )
    by_app: dict[UUID, list[Incident]] = {aid: [] for aid in app_ids}
    for inc in rows:
        by_app.setdefault(inc.application_id, []).append(inc)

    health_map = {aid: _derive_app_health(items) for aid, items in by_app.items()}
    pulse_items = [
        EcosystemPulseItemDTO(
            incident_id=inc.id,
            application_id=inc.application_id,
            title=inc.title,
            category=inc.category,
            severity=inc.severity,
            status=inc.status,
            estimated_affected_users=inc.estimated_affected_users,
            updated_at=inc.updated_at,
        )
        for inc in rows[:limit]
    ]
    return health_map, pulse_items


async def fetch_app_public_pulse(
    session: AsyncSession,
    application_id: UUID,
    viewer_user_id: UUID | None = None,
    limit: int = 10,
) -> tuple[str, int, int, list[PublicPulseIncidentDTO]]:
    """Load public reliability health and active/recent incidents for one app."""
    rows = list(
        (
            await session.execute(
                select(Incident)
                .where(Incident.application_id == application_id)
                .order_by(Incident.estimated_affected_users.desc(), Incident.updated_at.desc())
            )
        )
        .scalars()
        .all()
    )
    health_status = _derive_app_health(rows)
    open_count = sum(1 for inc in rows if inc.status in OPEN_INCIDENT_STATUSES)
    resolved_count = sum(1 for inc in rows if inc.status in ("resolved", "verified", "closed"))

    open_first = sorted(
        rows,
        key=lambda inc: (
            inc.status in OPEN_INCIDENT_STATUSES,
            inc.estimated_affected_users,
            inc.updated_at,
        ),
        reverse=True,
    )[:limit]

    voted_ids: set[UUID] = set()
    if viewer_user_id is not None and open_first:
        inc_ids = [inc.id for inc in open_first]
        voted_rows = (
            (
                await session.execute(
                    select(IncidentVote.incident_id).where(
                        IncidentVote.application_id == application_id,
                        IncidentVote.user_id == viewer_user_id,
                        IncidentVote.incident_id.in_(inc_ids),
                    )
                )
            )
            .scalars()
            .all()
        )
        voted_ids = set(voted_rows)

    public_items = [
        PublicPulseIncidentDTO(
            id=inc.id,
            application_id=inc.application_id,
            title=inc.title,
            category=inc.category,
            severity=inc.severity,
            status=inc.status,
            report_count=inc.report_count,
            estimated_affected_users=inc.estimated_affected_users,
            updated_at=inc.updated_at,
            viewer_has_voted=inc.id in voted_ids,
        )
        for inc in open_first
    ]
    return health_status, open_count, resolved_count, public_items


async def record_incident_me_too_vote(
    session: AsyncSession,
    application_id: UUID,
    incident_id: UUID,
    user_id: UUID,
) -> MeTooVoteResultDTO:
    """Record a unique 'Me Too (+1)' Pioneer confirmation vote scoped strictly to app_id."""
    incident = await _get_app_incident_or_404(session, incident_id, application_id)
    existing_vote = (
        await session.execute(
            select(IncidentVote).where(
                IncidentVote.application_id == application_id,
                IncidentVote.incident_id == incident.id,
                IncidentVote.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if existing_vote is not None:
        return MeTooVoteResultDTO(
            incident_id=incident.id,
            estimated_affected_users=incident.estimated_affected_users,
            already_voted=True,
        )

    vote = IncidentVote(
        application_id=application_id,
        incident_id=incident.id,
        user_id=user_id,
    )
    session.add(vote)
    incident.estimated_affected_users += 1
    await session.commit()
    await session.refresh(incident)
    return MeTooVoteResultDTO(
        incident_id=incident.id,
        estimated_affected_users=incident.estimated_affected_users,
        already_voted=False,
    )
