"""intelligence.orchestrator: End-to-end async report analysis with safe fallback."""

import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.incidents.contracts import create_new_incident_from_report
from app.modules.intelligence.duplicate_service import match_or_create_incident
from app.modules.intelligence.gemini_client import GeminiAnalyzer
from app.modules.intelligence.service import (
    run_extraction_and_embedding,
    run_investigation_synthesis,
    save_ai_investigation,
)
from app.modules.reporting.contracts import get_report_for_ai, update_report_ai_state
from app.shared.config import Settings
from app.shared.storage import StorageService

logger = logging.getLogger(__name__)


async def process_submitted_report(
    session: AsyncSession,
    report_id: UUID,
    application_id: UUID,
    storage: StorageService,
    analyzer: GeminiAnalyzer,
    settings: Settings,
) -> None:
    """Run extraction, duplicate detection, and investigation synthesis for a new report."""
    report = await get_report_for_ai(session, report_id, application_id)
    if report is None:
        return

    await update_report_ai_state(
        session=session,
        report_id=report_id,
        application_id=application_id,
        ai_status="processing",
        report_status="analysing",
    )
    await session.flush()

    try:
        images: list[tuple[bytes, str]] = []
        for att in report.attachments:
            raw = await storage.read_bytes(att.storage_key)
            images.append((raw, att.mime_type))

        _redacted, extraction, embedding = await run_extraction_and_embedding(
            title=report.title,
            description=report.description,
            category=report.category,
            steps_to_reproduce=report.steps_to_reproduce,
            device_browser_info=report.device_browser_info,
            images=images,
            analyzer=analyzer,
            settings=settings,
        )

        match_result = await match_or_create_incident(
            session=session,
            application_id=application_id,
            report_title=report.title,
            extraction=extraction,
            embedding=embedding,
        )

        plan = await run_investigation_synthesis(
            extraction=extraction,
            incident_report_count=match_result.report_count,
            estimated_affected_users=match_result.estimated_affected_users,
            analyzer=analyzer,
        )

        await save_ai_investigation(
            session=session,
            report_id=report.id,
            application_id=application_id,
            extraction=extraction,
            plan=plan,
            model_name=settings.gemini_analysis_model,
        )

        await update_report_ai_state(
            session=session,
            report_id=report.id,
            application_id=application_id,
            ai_status="completed",
            report_status="under_review",
            incident_id=match_result.incident_id,
            duplicate_confidence=match_result.similarity,
            duplicate_review_status=match_result.review_status,
            embedding=embedding,
        )
        await session.commit()
    except Exception as exc:
        logger.warning("AI pipeline failed for report %s: %s", report_id, exc)
        await session.rollback()

        fallback = await create_new_incident_from_report(
            session=session,
            application_id=application_id,
            title=report.title,
            summary="AI analysis unavailable; awaiting manual developer review.",
            category=report.category,
            severity="medium" if report.category not in ("payment", "auth") else "high",
            centroid_embedding=None,
            status_value="under_review",
        )
        await update_report_ai_state(
            session=session,
            report_id=report.id,
            application_id=application_id,
            ai_status="failed",
            report_status="under_review",
            incident_id=fallback.incident_id,
            ai_error_message=str(exc)[:300],
        )
        await session.commit()
