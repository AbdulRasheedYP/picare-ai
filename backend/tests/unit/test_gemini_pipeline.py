"""Unit tests for Gemini multimodal extraction, investigation synthesis, retries, and guardrails."""

from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.intelligence.gemini_client import GeminiPipelineError, GoogleGeminiAnalyzer
from app.modules.intelligence.models import AIInvestigation
from app.modules.intelligence.prompts import enforce_ai_guardrails
from app.modules.intelligence.schemas import (
    ExtractionResult,
    HypothesisItem,
    InvestigationPlan,
)
from app.modules.intelligence.service import (
    run_extraction_and_embedding,
    run_investigation_synthesis,
    save_ai_investigation,
)
from app.shared.config import Settings


class StubGeminiAnalyzer:
    """Deterministic stub capturing prompts and images sent to Gemini."""

    def __init__(
        self,
        extraction: ExtractionResult,
        plan: InvestigationPlan,
        embedding: list[float] | None = None,
    ) -> None:
        self.extraction = extraction
        self.plan = plan
        self.embedding = embedding or [0.1] * 768
        self.last_extraction_prompt = ""
        self.last_images: list[tuple[bytes, str]] = []
        self.last_investigation_prompt = ""

    async def extract_report_facts(
        self,
        prompt: str,
        images: list[tuple[bytes, str]],
    ) -> ExtractionResult:
        self.last_extraction_prompt = prompt
        self.last_images = images
        return self.extraction

    async def synthesize_investigation(self, prompt: str) -> InvestigationPlan:
        self.last_investigation_prompt = prompt
        return self.plan

    async def generate_embedding(self, text: str, dims: int) -> list[float]:
        return self.embedding[:dims]


async def test_extraction_redacts_pii_passes_images_and_elevates_payment_severity() -> None:
    """Secrets are redacted before Gemini, images pass through, and payment floors apply."""
    settings = Settings(env="development", gemini_api_key="test-placeholder")
    stub = StubGeminiAnalyzer(
        extraction=ExtractionResult(
            structured_summary="Checkout payment callback stalls after approval.",
            classified_category="payment",
            confirmed_facts=["Spinner remains visible on Step 3."],
            missing_information=["Pi Browser version"],
            recommended_severity="low",
            severity_reasoning="Single user report.",
        ),
        plan=InvestigationPlan(),
    )

    secret_email = "pioneer.private@example.com"
    secret_key = "sk-" + "SensitiveDemoKey123456789"
    redacted, extraction, embedding = await run_extraction_and_embedding(
        title=f"Payment failed for {secret_email}",
        description=f"Checkout froze with api key {secret_key} during confirmation.",
        category="payment",
        steps_to_reproduce="Tap Pay with Pi",
        device_browser_info={"os": "Android"},
        images=[(b"pngbytes", "image/png")],
        analyzer=stub,
        settings=settings,
    )

    assert secret_email not in stub.last_extraction_prompt
    assert secret_key not in stub.last_extraction_prompt
    assert "[REDACTED_EMAIL]" in redacted.title
    assert "[REDACTED_KEY]" in redacted.description
    assert stub.last_images == [(b"pngbytes", "image/png")]
    assert extraction.recommended_severity == "medium"
    assert len(embedding) == 768


def test_enforce_ai_guardrails_sanitizes_forbidden_system_claims() -> None:
    """AI claims of inspecting logs/code or 100% confirmed root cause are scrubbed."""
    unsafe_plan = InvestigationPlan(
        ai_hypotheses=[
            HypothesisItem(
                cause="We inspected your server logs and root cause is 100% confirmed.",
                confidence="high",
                evidence_basis="We accessed your source code.",
            )
        ],
        debugging_steps=["Check backend payment completion webhook logs manually."],
        potential_solutions=["Add idempotency key check on payment approval endpoint."],
        verification_checklist=["Verify payment succeeds once and rejects duplicate callbacks."],
    )

    safe_plan = enforce_ai_guardrails(unsafe_plan)
    assert "server logs" not in safe_plan.ai_hypotheses[0].cause.lower()
    assert "100% confirmed" not in safe_plan.ai_hypotheses[0].cause.lower()
    assert "source code" not in safe_plan.ai_hypotheses[0].evidence_basis.lower()
    assert safe_plan.debugging_steps == ["Check backend payment completion webhook logs manually."]


async def test_investigation_synthesis_and_persistence() -> None:
    """Synthesis passes incident scope and save_ai_investigation populates application_id."""
    extraction = ExtractionResult(
        structured_summary="Pi auth callback fails on Android Pi Browser.",
        classified_category="auth",
        confirmed_facts=["Login redirects back with blank state."],
        missing_information=["SDK version"],
        recommended_severity="critical",
        severity_reasoning="Blocks login completely.",
    )
    stub = StubGeminiAnalyzer(
        extraction=extraction,
        plan=InvestigationPlan(
            ai_hypotheses=[
                HypothesisItem(
                    cause="Session cookie blocked in WebView context.",
                    confidence="medium",
                    evidence_basis="Blank state after redirect.",
                )
            ],
            debugging_steps=["Verify SameSite cookie attributes in Pi Browser."],
            potential_solutions=["Ensure HTTPS and SameSite=Lax/None compatibility."],
            verification_checklist=["Sign in via Pi Browser Android and verify /auth/me 200."],
        ),
    )

    plan = await run_investigation_synthesis(
        extraction=extraction,
        incident_report_count=4,
        estimated_affected_users=3,
        analyzer=stub,
    )
    assert "4 report(s)" in stub.last_investigation_prompt
    assert "~3 affected Pioneer(s)" in stub.last_investigation_prompt

    session = MagicMock(spec=AsyncSession)
    report_id = uuid4()
    app_id = uuid4()
    record = await save_ai_investigation(
        session=session,
        report_id=report_id,
        application_id=app_id,
        extraction=extraction,
        plan=plan,
        model_name="gemini-2.5-flash",
    )
    session.add.assert_called_once()
    assert isinstance(record, AIInvestigation)
    assert record.application_id == app_id
    assert record.report_id == report_id
    assert record.recommended_severity == "critical"


async def test_google_gemini_analyzer_requires_api_key_and_retries() -> None:
    """Missing API key raises GeminiPipelineError; transient errors retry up to max_retries."""
    missing_key_client = GoogleGeminiAnalyzer(Settings(env="development", gemini_api_key=""))
    with pytest.raises(GeminiPipelineError, match="GEMINI_API_KEY"):
        await missing_key_client.synthesize_investigation("test prompt")

    retry_client = GoogleGeminiAnalyzer(
        Settings(env="development", gemini_api_key="configured"),
        max_retries=2,
        retry_base_delay=0.0,
    )
    attempts = 0

    def flaky_fn() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise RuntimeError("Transient 503")
        return "ok"

    result = await retry_client._run_with_retries(flaky_fn)  # type: ignore[type-var]
    assert result == "ok"
    assert attempts == 2

    def always_fails() -> str:
        raise RuntimeError("Persistent failure")

    with pytest.raises(GeminiPipelineError, match="failed after retries"):
        await retry_client._run_with_retries(always_fails)  # type: ignore[type-var]
