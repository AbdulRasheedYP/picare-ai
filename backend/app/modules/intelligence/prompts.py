"""intelligence.prompts: System prompts, builders, and PRD guardrail sanitizers."""

import json
import re
from typing import Any

from app.modules.intelligence.redaction import RedactedReportText
from app.modules.intelligence.schemas import (
    ExtractionResult,
    HypothesisItem,
    InvestigationPlan,
)

PROMPT_VERSION = "v1"

EXTRACTION_SYSTEM_PROMPT = """You are PiCare AI's Technical Triage Analyst for Pi Network apps.
Analyze the redacted customer issue report and any attached screenshots.

STRICT RULES:
1. In `confirmed_facts`, include ONLY symptoms directly stated by the user or visibly shown
   in attached screenshots. Never put guesses or assumptions in `confirmed_facts`.
2. In `missing_information`, list technical context needed to narrow down the issue.
3. Severity scoring:
   - `critical`: Blocks Pi payments/transactions, breaks Pi authentication, or crashes on launch.
   - `high`: Major feature unusable without workaround, or widespread failure.
   - `medium`: Partial degradation with workaround, or isolated functional bug.
   - `low`: Minor UI/cosmetic glitch or typo.
4. Never claim you have inspected backend logs, databases, or source code."""

INVESTIGATION_SYSTEM_PROMPT = """You are PiCare AI's Senior Debugging Advisor for Pi Network apps.
Based ONLY on the extracted confirmed facts and incident context, generate actionable developer
recommendations.

STRICT SAFETY GUARDRAILS:
1. Every item in `ai_hypotheses` is an UNVERIFIED hypothesis — never claim a root cause is
   confirmed.
2. NEVER claim access to the application's source code, server logs, or production database.
3. All `potential_solutions` are advisory suggestions for a human developer to review and test;
   never instruct automatic execution.
4. Consider Pi ecosystem patterns where relevant: Pi SDK `Pi.authenticate`, incomplete Pi
   Payment callbacks, Pi Browser WebView cookie/storage behavior, and PiNet routing timeouts."""

FORBIDDEN_SYSTEM_CLAIMS = re.compile(
    r"(?i)\b(?:we\s+(?:checked|inspected|accessed|read)\s+(?:your\s+)?(?:server\s+logs|backend\s+logs|source\s+code|database)|root\s+cause\s+is\s+100%\s+confirmed)\b"
)


def build_extraction_prompt(
    redacted: RedactedReportText,
    original_category: str,
    device_browser_info: dict[str, Any] | None,
) -> str:
    """Build deterministic user prompt for Step 1 multimodal extraction."""
    device_str = json.dumps(device_browser_info) if device_browser_info else "Not provided"
    steps = redacted.steps_to_reproduce or "Not provided"
    return (
        f"Title: {redacted.title}\n"
        f"Reporter-selected category: {original_category}\n"
        f"Description: {redacted.description}\n"
        f"Steps to reproduce: {steps}\n"
        f"Consented device/browser info: {device_str}\n"
    )


def build_embedding_text(
    classified_category: str,
    redacted: RedactedReportText,
    structured_summary: str,
) -> str:
    """Build normalized text input for 768-dim pgvector semantic similarity."""
    return (
        f"Category: {classified_category}\n"
        f"Title: {redacted.title}\n"
        f"Summary: {structured_summary}\n"
        f"Details: {redacted.description}"
    )


def build_investigation_prompt(
    extraction: ExtractionResult,
    incident_report_count: int = 1,
    estimated_affected_users: int = 1,
) -> str:
    """Build user prompt for Step 3 multi-step investigation synthesis."""
    facts = "\n".join(f"- {f}" for f in extraction.confirmed_facts) or "- None specified"
    gaps = "\n".join(f"- {g}" for g in extraction.missing_information) or "- None"
    return (
        f"Structured Summary: {extraction.structured_summary}\n"
        f"Category: {extraction.classified_category}\n"
        f"Recommended Severity: {extraction.recommended_severity} "
        f"({extraction.severity_reasoning})\n"
        f"Incident Scope: {incident_report_count} report(s), "
        f"~{estimated_affected_users} affected Pioneer(s)\n"
        f"Confirmed Facts:\n{facts}\n"
        f"Missing Information:\n{gaps}\n"
    )


def _sanitize_claim(text: str) -> str:
    return FORBIDDEN_SYSTEM_CLAIMS.sub(
        "Unverified hypothesis based on report evidence (requires developer verification)",
        text,
    )


def enforce_ai_guardrails(plan: InvestigationPlan) -> InvestigationPlan:
    """Ensure AI output strictly complies with PRD non-fabrication and safety rules."""
    cleaned_hypotheses = [
        HypothesisItem(
            cause=_sanitize_claim(item.cause),
            confidence=item.confidence,
            evidence_basis=_sanitize_claim(item.evidence_basis),
        )
        for item in plan.ai_hypotheses
    ]
    return InvestigationPlan(
        ai_hypotheses=cleaned_hypotheses,
        debugging_steps=[_sanitize_claim(step) for step in plan.debugging_steps],
        potential_solutions=[_sanitize_claim(sol) for sol in plan.potential_solutions],
        verification_checklist=[_sanitize_claim(chk) for chk in plan.verification_checklist],
    )
