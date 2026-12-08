"""Unit tests for pgvector duplicate matching, centroid math, isolation, and fallback."""

import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.incidents.models import Incident
from app.modules.incidents.service import (
    compute_escalated_severity,
    compute_running_centroid,
    search_similar_open_incidents,
)
from app.modules.intelligence.duplicate_service import (
    classify_similarity,
    match_or_create_incident,
)
from app.modules.intelligence.gemini_client import GeminiPipelineError
from app.modules.intelligence.models import AIInvestigation
from app.modules.intelligence.orchestrator import process_submitted_report
from app.modules.intelligence.schemas import (
    ExtractionResult,
    HypothesisItem,
    InvestigationPlan,
)
from app.modules.reporting.models import IssueReport, ReportAttachment
from app.shared.config import Settings
from app.shared.storage import LocalStorageService


def test_similarity_threshold_classification() -> None:
    """Cosine similarity thresholds map cleanly to auto_linked, needs_review, and none."""
    assert classify_similarity(0.92) == "auto_linked"
    assert classify_similarity(0.86) == "auto_linked"
    assert classify_similarity(0.80) == "needs_review"
    assert classify_similarity(0.72) == "needs_review"
    assert classify_similarity(0.719) == "none"


def test_running_centroid_normalization_and_severity_escalation() -> None:
    """Centroid updates remain L2-normalized and severity escalates unless overridden."""
    c_new = compute_running_centroid(
        [1.0, 0.0, 0.0], existing_count=1, new_embedding=[0.0, 1.0, 0.0]
    )
    norm = math.sqrt(sum(v * v for v in c_new))
    assert math.isclose(norm, 1.0, rel_tol=1e-6)
    assert math.isclose(c_new[0], c_new[1], rel_tol=1e-6)

    assert compute_escalated_severity("medium", "low", 5, severity_overridden=False) == "high"
    assert compute_escalated_severity("high", "medium", 15, severity_overridden=False) == "critical"
    assert compute_escalated_severity("low", "critical", 20, severity_overridden=True) == "low"


async def test_vector_search_enforces_application_id_isolation() -> None:
    """pgvector similarity search SQL must filter explicitly by application_id."""
    app1_id = uuid4()
    app2_id = uuid4()
    inc_app1 = Incident(
        id=uuid4(),
        application_id=app1_id,
        title="App 1 bug",
        summary="Bug",
        category="payment",
        severity="high",
        status="under_review",
        report_count=1,
        estimated_affected_users=1,
        centroid_embedding=[1.0] * 768,
    )
    inc_app2 = Incident(
        id=uuid4(),
        application_id=app2_id,
        title="App 2 bug",
        summary="Bug",
        category="payment",
        severity="high",
        status="under_review",
        report_count=1,
        estimated_affected_users=1,
        centroid_embedding=[1.0] * 768,
    )

    session = AsyncMock(spec=AsyncSession)

    async def fake_execute(stmt: Any) -> MagicMock:
        compiled = stmt.compile()
        sql_text = str(compiled)
        assert "incidents.application_id =" in sql_text
        requested_app = next(v for v in compiled.params.values() if isinstance(v, UUID))
        res = MagicMock()
        if requested_app == app1_id:
            res.all.return_value = [(inc_app1, 0.95)]
        else:
            res.all.return_value = [(inc_app2, 0.95)]
        return res

    session.execute.side_effect = fake_execute

    matches = await search_similar_open_incidents(session, app1_id, [1.0] * 768)
    assert len(matches) == 1
    assert matches[0].id == inc_app1.id
    assert matches[0].title == "App 1 bug"


class FakePipelineDB:
    """In-memory AsyncSession simulator for full duplicate + orchestration tests."""

    def __init__(self) -> None:
        self.reports: dict[UUID, IssueReport] = {}
        self.attachments: list[ReportAttachment] = []
        self.incidents: dict[UUID, Incident] = {}
        self.investigations: list[AIInvestigation] = []

    def build_session(self) -> AsyncMock:
        session = AsyncMock(spec=AsyncSession)
        now = datetime.now(UTC)

        def _add(obj: object) -> None:
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()  # type: ignore[attr-defined]
            if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
                obj.created_at = now  # type: ignore[attr-defined]
            if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
                obj.updated_at = now  # type: ignore[attr-defined]
            if isinstance(obj, Incident):
                self.incidents[obj.id] = obj
            elif isinstance(obj, AIInvestigation):
                self.investigations.append(obj)

        async def _execute(stmt: Any) -> MagicMock:
            result = MagicMock()
            compiled = stmt.compile()
            sql_text = str(compiled)
            params = list(compiled.params.values())

            if "count(distinct(" in sql_text.lower():
                inc_id, app_id = params[0], params[1]
                distinct_users = {
                    r.reporter_user_id
                    for r in self.reports.values()
                    if r.incident_id == inc_id and r.application_id == app_id
                }
                result.scalar.return_value = len(distinct_users)
                return result

            entities = [d.get("entity") for d in stmt.column_descriptions]
            if Incident in entities and len(entities) == 2:
                app_id = next(v for v in params if isinstance(v, UUID))
                matches = [
                    (inc, 0.91)
                    for inc in self.incidents.values()
                    if inc.application_id == app_id
                    and inc.status != "closed"
                    and inc.centroid_embedding is not None
                ]
                result.all.return_value = matches
                return result

            if entities == [Incident]:
                inc_id, app_id = params[0], params[1]
                inc = self.incidents.get(inc_id)
                found = inc if inc and inc.application_id == app_id else None
                result.scalar_one.return_value = found
                result.scalar_one_or_none.return_value = found
                return result

            if entities == [IssueReport]:
                rep_id, app_id = params[0], params[1]
                rep = self.reports.get(rep_id)
                found_rep = rep if rep and rep.application_id == app_id else None
                result.scalar_one_or_none.return_value = found_rep
                return result

            if entities == [ReportAttachment]:
                rep_id, app_id = params[0], params[1]
                atts = [
                    a
                    for a in self.attachments
                    if a.report_id == rep_id and a.application_id == app_id
                ]
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = atts
                result.scalars.return_value = scalars_mock
                return result

            return result

        session.add.side_effect = _add
        session.execute.side_effect = _execute
        return session


class StubOrchestratorAnalyzer:
    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail

    async def extract_report_facts(
        self, prompt: str, images: list[tuple[bytes, str]]
    ) -> ExtractionResult:
        if self.should_fail:
            raise GeminiPipelineError("Gemini upstream 503")
        return ExtractionResult(
            structured_summary="Checkout spinner hangs on Pi payment confirmation.",
            classified_category="payment",
            confirmed_facts=["Checkout hangs on Step 3."],
            missing_information=["Browser version"],
            recommended_severity="critical",
            severity_reasoning="Blocks Pi payment completion.",
        )

    async def synthesize_investigation(self, prompt: str) -> InvestigationPlan:
        return InvestigationPlan(
            ai_hypotheses=[
                HypothesisItem(
                    cause="Callback timeout in payment completion endpoint.",
                    confidence="medium",
                    evidence_basis="Spinner hangs on Step 3.",
                )
            ],
            debugging_steps=["Inspect payment completion API timing."],
            potential_solutions=["Ensure idempotent async acknowledgement."],
            verification_checklist=["Test end-to-end payment in Pi Browser Sandbox."],
        )

    async def generate_embedding(self, text: str, dims: int) -> list[float]:
        vec = [0.0] * dims
        vec[0] = 1.0
        return vec


async def test_duplicate_auto_link_and_orchestrator_end_to_end(tmp_path: Path) -> None:
    """First report creates incident; second similar report auto-links and persists analysis."""
    db = FakePipelineDB()
    session = db.build_session()
    app_id = uuid4()
    storage = LocalStorageService(str(tmp_path))
    analyzer = StubOrchestratorAnalyzer()
    settings = Settings(env="development", gemini_api_key="test-key")

    rep1_id = uuid4()
    db.reports[rep1_id] = IssueReport(
        id=rep1_id,
        application_id=app_id,
        reporter_user_id=uuid4(),
        tracking_ref="PIC-2026-000101",
        title="Payment stuck on Step 3",
        description="Spinner hangs after approving payment.",
        category="payment",
        ai_status="pending",
        status="reported",
    )

    await process_submitted_report(session, rep1_id, app_id, storage, analyzer, settings)
    assert db.reports[rep1_id].ai_status == "completed"
    assert db.reports[rep1_id].status == "under_review"
    assert len(db.incidents) == 1
    assert len(db.investigations) == 1

    # Second Pioneer submits a semantically similar report -> links to existing incident
    rep2_id = uuid4()
    db.reports[rep2_id] = IssueReport(
        id=rep2_id,
        application_id=app_id,
        reporter_user_id=uuid4(),
        tracking_ref="PIC-2026-000102",
        title="Checkout payment hangs",
        description="Checkout keeps spinning after Pi approval.",
        category="payment",
        ai_status="pending",
        status="reported",
    )
    await process_submitted_report(session, rep2_id, app_id, storage, analyzer, settings)
    assert len(db.incidents) == 1
    linked_inc = next(iter(db.incidents.values()))
    assert linked_inc.report_count == 2
    assert db.reports[rep2_id].duplicate_review_status == "auto_linked"
    assert db.reports[rep2_id].incident_id == linked_inc.id


async def test_orchestrator_creates_fallback_incident_on_gemini_failure(tmp_path: Path) -> None:
    """If Gemini fails, report is preserved under a fallback incident with ai_status=failed."""
    db = FakePipelineDB()
    session = db.build_session()
    app_id = uuid4()
    rep_id = uuid4()
    db.reports[rep_id] = IssueReport(
        id=rep_id,
        application_id=app_id,
        reporter_user_id=uuid4(),
        tracking_ref="PIC-2026-000201",
        title="App crashes on payment",
        description="Crashes immediately when opening payment sheet.",
        category="payment",
        ai_status="pending",
        status="reported",
    )

    await process_submitted_report(
        session=session,
        report_id=rep_id,
        application_id=app_id,
        storage=LocalStorageService(str(tmp_path)),
        analyzer=StubOrchestratorAnalyzer(should_fail=True),
        settings=Settings(env="development", gemini_api_key="test-key"),
    )

    assert db.reports[rep_id].ai_status == "failed"
    assert db.reports[rep_id].status == "under_review"
    assert db.reports[rep_id].incident_id is not None
    assert "Gemini upstream 503" in (db.reports[rep_id].ai_error_message or "")
    assert len(db.incidents) == 1


@pytest.mark.parametrize("similarity", [0.80, 0.72])
async def test_needs_review_threshold_links_with_review_flag(similarity: float) -> None:
    """Matches between 0.72 and 0.859 flag duplicate_review_status='needs_review'."""
    app_id = uuid4()
    inc_id = uuid4()
    db = FakePipelineDB()
    db.incidents[inc_id] = Incident(
        id=inc_id,
        application_id=app_id,
        title="Existing incident",
        summary="Summary",
        category="ui_ux",
        severity="medium",
        status="under_review",
        report_count=1,
        estimated_affected_users=1,
        centroid_embedding=[1.0] * 768,
    )
    session = db.build_session()

    async def custom_execute(stmt: Any) -> MagicMock:
        res = MagicMock()
        compiled = stmt.compile()
        sql_text = str(compiled)
        entities = [d.get("entity") for d in stmt.column_descriptions]
        if Incident in entities and len(entities) == 2:
            res.all.return_value = [(db.incidents[inc_id], similarity)]
            return res
        if "count(distinct(" in sql_text.lower():
            res.scalar.return_value = 1
            return res
        res.scalar_one.return_value = db.incidents[inc_id]
        return res

    session.execute.side_effect = custom_execute

    match = await match_or_create_incident(
        session=session,
        application_id=app_id,
        report_title="Maybe duplicate",
        extraction=ExtractionResult(
            structured_summary="Possible UI match.",
            classified_category="ui_ux",
            recommended_severity="medium",
            severity_reasoning="Isolated UI issue.",
        ),
        embedding=[1.0] * 768,
    )
    assert match.review_status == "needs_review"
    assert match.incident_id == inc_id
