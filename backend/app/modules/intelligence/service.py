"""intelligence.service: Multimodal analysis, investigation synthesis, and persistence."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.intelligence.contracts import AIInvestigationDTO
from app.modules.intelligence.gemini_client import GeminiAnalyzer
from app.modules.intelligence.models import AIInvestigation
from app.modules.intelligence.prompts import (
    PROMPT_VERSION,
    build_embedding_text,
    build_extraction_prompt,
    build_investigation_prompt,
    enforce_ai_guardrails,
)
from app.modules.intelligence.redaction import RedactedReportText, redact_report_text
from app.modules.intelligence.schemas import ExtractionResult, InvestigationPlan
from app.shared.config import Settings


def _apply_severity_floor(extraction: ExtractionResult) -> ExtractionResult:
    """Ensure payment and authentication failures are never classified below medium."""
    if (
        extraction.classified_category in ("payment", "auth")
        and extraction.recommended_severity == "low"
    ):
        return extraction.model_copy(
            update={
                "recommended_severity": "medium",
                "severity_reasoning": (
                    f"{extraction.severity_reasoning} "
                    "[Elevated from low because payment/auth issues directly impact core utility.]"
                ),
            }
        )
    return extraction


async def run_extraction_and_embedding(
    title: str,
    description: str,
    category: str,
    steps_to_reproduce: str | None,
    device_browser_info: dict[str, Any] | None,
    images: list[tuple[bytes, str]],
    analyzer: GeminiAnalyzer,
    settings: Settings,
) -> tuple[RedactedReportText, ExtractionResult, list[float]]:
    """Redact user text, run Step 1 Gemini extraction, and generate 768-dim embedding."""
    redacted = redact_report_text(title, description, steps_to_reproduce)
    prompt = build_extraction_prompt(redacted, category, device_browser_info)
    extraction = await analyzer.extract_report_facts(prompt, images)
    extraction = _apply_severity_floor(extraction)

    emb_text = build_embedding_text(
        classified_category=extraction.classified_category,
        redacted=redacted,
        structured_summary=extraction.structured_summary,
    )
    embedding = await analyzer.generate_embedding(emb_text, settings.gemini_embedding_dims)
    return redacted, extraction, embedding


async def run_investigation_synthesis(
    extraction: ExtractionResult,
    incident_report_count: int,
    estimated_affected_users: int,
    analyzer: GeminiAnalyzer,
) -> InvestigationPlan:
    """Run Step 3 Gemini investigation synthesis and apply PRD safety guardrails."""
    prompt = build_investigation_prompt(
        extraction=extraction,
        incident_report_count=incident_report_count,
        estimated_affected_users=estimated_affected_users,
    )
    raw_plan = await analyzer.synthesize_investigation(prompt)
    return enforce_ai_guardrails(raw_plan)


async def save_ai_investigation(
    session: AsyncSession,
    report_id: UUID,
    application_id: UUID,
    extraction: ExtractionResult,
    plan: InvestigationPlan,
    model_name: str,
) -> AIInvestigation:
    """Persist structured AI investigation result scoped to application_id."""
    record = AIInvestigation(
        report_id=report_id,
        application_id=application_id,
        structured_summary=extraction.structured_summary,
        confirmed_facts=list(extraction.confirmed_facts),
        missing_information=list(extraction.missing_information),
        ai_hypotheses=[item.model_dump() for item in plan.ai_hypotheses],
        recommended_severity=extraction.recommended_severity,
        severity_reasoning=extraction.severity_reasoning,
        debugging_steps=list(plan.debugging_steps),
        potential_solutions=list(plan.potential_solutions),
        verification_checklist=list(plan.verification_checklist),
        model_name=model_name,
        prompt_version=PROMPT_VERSION,
    )
    session.add(record)
    return record


async def fetch_investigations_by_report_ids(
    session: AsyncSession,
    report_ids: list[UUID],
    application_id: UUID,
) -> dict[UUID, AIInvestigationDTO]:
    """Load AI investigations for reports strictly scoped by application_id."""
    if not report_ids:
        return {}
    stmt = select(AIInvestigation).where(
        AIInvestigation.application_id == application_id,
        AIInvestigation.report_id.in_(report_ids),
    )
    rows = (await session.execute(stmt)).scalars().all()
    return {
        row.report_id: AIInvestigationDTO(
            id=row.id,
            report_id=row.report_id,
            structured_summary=row.structured_summary,
            confirmed_facts=list(row.confirmed_facts),
            missing_information=list(row.missing_information),
            ai_hypotheses=list(row.ai_hypotheses),
            recommended_severity=row.recommended_severity,
            severity_reasoning=row.severity_reasoning,
            debugging_steps=list(row.debugging_steps),
            potential_solutions=list(row.potential_solutions),
            verification_checklist=list(row.verification_checklist),
            model_name=row.model_name,
            prompt_version=row.prompt_version,
            created_at=row.created_at,
        )
        for row in rows
    }
