"""End-to-end verification of all 9 PRD Acceptance Criteria across all modules."""

import io
import math
import secrets
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image

from app.main import create_app
from app.modules.audit.models import AuditLog
from app.modules.identity.contracts import get_app_settings
from app.modules.identity.models import User
from app.modules.identity.pi_client import PiUserPayload
from app.modules.identity.router import get_pi_verifier
from app.modules.incidents.models import Incident
from app.modules.intelligence.models import AIInvestigation
from app.modules.intelligence.orchestrator import process_submitted_report
from app.modules.intelligence.schemas import ExtractionResult, HypothesisItem, InvestigationPlan
from app.modules.reporting.contracts import ReportSubmittedEvent
from app.modules.reporting.models import IssueReport, ReportAttachment, ReportFollowup
from app.modules.tenancy.models import Application, Organization, OrganizationMember
from app.shared.config import Settings
from app.shared.database import get_db_session
from app.shared.events import EventBus
from app.shared.storage import get_storage_service


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (4, 4), color=(16, 120, 200))
    img.save(buf, format="PNG")
    return buf.getvalue()


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _extract_param_uuids(params: dict[str, Any]) -> set[UUID]:
    found: set[UUID] = set()
    for value in params.values():
        if isinstance(value, UUID):
            found.add(value)
        elif isinstance(value, list | tuple):
            for item in value:
                if isinstance(item, UUID):
                    found.add(item)
    return found


class FakeE2EDB:
    """Full-stack in-memory AsyncSession simulator for end-to-end acceptance flows."""

    def __init__(self) -> None:
        self.users: dict[UUID, User] = {}
        self.orgs: dict[UUID, Organization] = {}
        self.members: dict[UUID, OrganizationMember] = {}
        self.apps: dict[UUID, Application] = {}
        self.incidents: dict[UUID, Incident] = {}
        self.reports: dict[UUID, IssueReport] = {}
        self.attachments: dict[UUID, ReportAttachment] = {}
        self.followups: dict[UUID, ReportFollowup] = {}
        self.investigations: dict[UUID, AIInvestigation] = {}
        self.audit_logs: list[AuditLog] = []
        self._seq_counter = 100

    def build_session(self) -> AsyncMock:
        """Build AsyncMock session backed by in-memory domain tables."""
        session = AsyncMock()
        now = datetime.now(UTC)

        def add_obj(obj: Any) -> None:
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()
            if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
                obj.created_at = now
            if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
                obj.updated_at = now

            if isinstance(obj, User):
                self.users[obj.id] = obj
            elif isinstance(obj, Organization):
                self.orgs[obj.id] = obj
            elif isinstance(obj, OrganizationMember):
                self.members[obj.id] = obj
            elif isinstance(obj, Application):
                self.apps[obj.id] = obj
            elif isinstance(obj, Incident):
                self.incidents[obj.id] = obj
            elif isinstance(obj, IssueReport):
                self.reports[obj.id] = obj
            elif isinstance(obj, ReportAttachment):
                self.attachments[obj.id] = obj
            elif isinstance(obj, ReportFollowup):
                self.followups[obj.id] = obj
            elif isinstance(obj, AIInvestigation):
                self.investigations[obj.id] = obj
            elif isinstance(obj, AuditLog):
                self.audit_logs.append(obj)

        session.add = MagicMock(side_effect=add_obj)
        session.flush = AsyncMock()
        session.commit = AsyncMock()
        session.refresh = AsyncMock()

        async def execute(stmt: Any) -> MagicMock:
            res = MagicMock()
            compiled = stmt.compile()
            sql_text = str(compiled)
            sql_lower = sql_text.lower()

            if "nextval('tracking_ref_seq')" in sql_lower:
                self._seq_counter += 1
                res.scalar.return_value = self._seq_counter
                return res

            params: dict[str, Any] = dict(compiled.params)
            entities = [d.get("entity") for d in stmt.column_descriptions]
            col_names = [d.get("name") for d in stmt.column_descriptions]
            all_uuids = _extract_param_uuids(params)

            if User in entities:
                if "users.pi_uid =" in sql_lower:
                    uid_val = next((v for k, v in params.items() if k.startswith("pi_uid_")), None)
                    matched_user = next(
                        (u for u in self.users.values() if u.pi_uid == uid_val), None
                    )
                else:
                    matched_user = next((u for u in self.users.values() if u.id in all_uuids), None)
                res.scalar_one_or_none.return_value = matched_user
                return res

            if Organization in entities and "role" in col_names:
                return res

            if Organization in entities:
                slug_val = next((v for k, v in params.items() if k.startswith("slug_")), None)
                if slug_val is not None:
                    matched_org = next((o for o in self.orgs.values() if o.slug == slug_val), None)
                else:
                    matched_org = next((o for o in self.orgs.values() if o.id in all_uuids), None)
                res.scalar_one_or_none.return_value = matched_org
                return res

            if OrganizationMember in entities:
                matched_member = next(
                    (
                        m
                        for m in self.members.values()
                        if m.organization_id in all_uuids and m.user_id in all_uuids
                    ),
                    None,
                )
                res.scalar_one_or_none.return_value = matched_member
                return res

            if Application in entities:
                slug_val = next(
                    (v for k, v in params.items() if k.startswith("reporting_slug_")), None
                )
                if slug_val is not None:
                    matched_app = next(
                        (a for a in self.apps.values() if a.reporting_slug == slug_val), None
                    )
                else:
                    matched_app = next((a for a in self.apps.values() if a.id in all_uuids), None)
                res.scalar_one_or_none.return_value = matched_app
                return res

            if col_names == ["id", "name"] and "applications" in sql_lower:
                res.all.return_value = [
                    (a.id, a.name) for a in self.apps.values() if a.id in all_uuids
                ]
                return res

            if "count(distinct(" in sql_lower and "issue_reports" in sql_lower:
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                inc_id = next((uid for uid in all_uuids if uid in self.incidents), None)
                distinct_users = {
                    r.reporter_user_id
                    for r in self.reports.values()
                    if (app_id is None or r.application_id == app_id)
                    and (inc_id is None or r.incident_id == inc_id)
                }
                res.scalar.return_value = max(1, len(distinct_users))
                return res

            if "count(" in sql_lower and "issue_reports" in sql_lower:
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                rows = [
                    r for r in self.reports.values() if app_id is None or r.application_id == app_id
                ]
                if "duplicate_review_status" in sql_lower:
                    rows = [r for r in rows if r.duplicate_review_status == "needs_review"]
                res.scalar.return_value = len(rows)
                return res

            if col_names == ["incident_id"]:
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                res.all.return_value = [
                    (r.incident_id,)
                    for r in self.reports.values()
                    if (app_id is None or r.application_id == app_id)
                    and r.duplicate_review_status == "needs_review"
                    and r.incident_id is not None
                ]
                return res

            if Incident in entities and len(entities) == 2:
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                query_vec = next(
                    (
                        v
                        for k, v in params.items()
                        if "centroid_embedding" in k and isinstance(v, list)
                    ),
                    None,
                )
                scored: list[tuple[Incident, float]] = []
                for inc in self.incidents.values():
                    if app_id is not None and inc.application_id != app_id:
                        continue
                    if inc.centroid_embedding is None or inc.status in ("resolved", "closed"):
                        continue
                    sim = (
                        _cosine_similarity(query_vec, list(inc.centroid_embedding))
                        if query_vec
                        else 0.95
                    )
                    scored.append((inc, sim))
                scored.sort(key=lambda pair: pair[1], reverse=True)
                res.all.return_value = scored[:5]
                return res

            if Incident in entities:
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                inc_id = next((uid for uid in all_uuids if uid in self.incidents), None)
                rows = [
                    i
                    for i in self.incidents.values()
                    if app_id is None or i.application_id == app_id
                ]
                if inc_id is not None:
                    rows = [i for i in rows if i.id == inc_id]
                res.scalar_one.return_value = rows[0] if rows else None
                res.scalar_one_or_none.return_value = rows[0] if rows else None
                res.scalars.return_value.all.return_value = rows
                return res

            if IssueReport in entities:
                rows = list(self.reports.values())
                ref_val = next(
                    (v for k, v in params.items() if k.startswith("tracking_ref_")), None
                )
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                rep_id = next((uid for uid in all_uuids if uid in self.reports), None)
                inc_id = next((uid for uid in all_uuids if uid in self.incidents), None)
                if app_id is not None:
                    rows = [r for r in rows if r.application_id == app_id]
                if ref_val is not None:
                    rows = [r for r in rows if r.tracking_ref == ref_val]
                if rep_id is not None:
                    rows = [r for r in rows if r.id == rep_id]
                if inc_id is not None:
                    rows = [r for r in rows if r.incident_id == inc_id]
                res.scalar_one_or_none.return_value = rows[0] if rows else None
                res.scalars.return_value.all.return_value = rows
                return res

            if ReportAttachment in entities:
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                atts = [
                    a
                    for a in self.attachments.values()
                    if (app_id is None or a.application_id == app_id)
                    and (a.id in all_uuids or a.report_id in all_uuids)
                ]
                res.scalar_one_or_none.return_value = atts[0] if atts else None
                res.scalars.return_value.all.return_value = atts
                return res

            if ReportFollowup in entities:
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                fus = [
                    f
                    for f in self.followups.values()
                    if (app_id is None or f.application_id == app_id) and f.report_id in all_uuids
                ]
                if "is_public is true" in sql_lower or "is_public = true" in sql_lower:
                    fus = [f for f in fus if f.is_public]
                res.scalars.return_value.all.return_value = fus
                return res

            if AIInvestigation in entities:
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                invs = [
                    inv
                    for inv in self.investigations.values()
                    if (app_id is None or inv.application_id == app_id)
                    and inv.report_id in all_uuids
                ]
                res.scalars.return_value.all.return_value = invs
                return res

            return res

        session.execute.side_effect = execute
        return session


class FakePiVerifier:
    """Resolve test Pi SDK tokens to deterministic Pioneer profiles."""

    async def verify_access_token(self, access_token: str) -> PiUserPayload:
        mapping = {
            "tok_dev": PiUserPayload(uid="pi_dev_1", username="dev_owner"),
            "tok_p1": PiUserPayload(uid="pi_cust_1", username="pioneer_one"),
            "tok_p2": PiUserPayload(uid="pi_cust_2", username="pioneer_two"),
        }
        return mapping[access_token]


class RecordingFakeAnalyzer:
    """Deterministic GeminiAnalyzer verifying secret redaction before analysis."""

    def __init__(self) -> None:
        self.seen_prompts: list[str] = []

    async def extract_report_facts(
        self,
        prompt: str,
        images: list[tuple[bytes, str]],
    ) -> ExtractionResult:
        self.seen_prompts.append(prompt)
        return ExtractionResult(
            structured_summary="Checkout payment stalls after Pioneer confirms payment.",
            confirmed_facts=[
                "Pioneer saw indefinite spinner after payment confirmation",
                f"Attached screenshot bytes provided: {len(images)} image(s)",
            ],
            missing_information=["Pi Browser exact build number"],
            classified_category="payment",
            recommended_severity="critical",
            severity_reasoning="Blocks customer checkout payment completion.",
        )

    async def synthesize_investigation(self, prompt: str) -> InvestigationPlan:
        self.seen_prompts.append(prompt)
        return InvestigationPlan(
            ai_hypotheses=[
                HypothesisItem(
                    cause="Payment callback timeout",
                    confidence="high",
                    evidence_basis="Symptom occurs right after payment approval modal.",
                )
            ],
            debugging_steps=["Inspect server-side /payments/complete callback latency"],
            potential_solutions=["Add timeout retry handling on approval webhook"],
            verification_checklist=["Confirm two real sandbox payments settle under 5s"],
        )

    async def generate_embedding(self, text: str, dims: int) -> list[float]:
        return [1.0] * dims


@pytest.mark.asyncio
async def test_all_9_mvp_acceptance_criteria_end_to_end(tmp_path: Any) -> None:
    """Verify PRD Section 7 Acceptance Criteria steps 1 through 9 in one integrated flow."""
    settings = Settings(
        env="development",
        enable_dev_mock_auth=False,
        session_secret_key=secrets.token_urlsafe(32),
        local_upload_dir=str(tmp_path),
    )
    db = FakeE2EDB()
    session = db.build_session()
    analyzer = RecordingFakeAnalyzer()
    captured_events: list[ReportSubmittedEvent] = []

    async def _collect(evt: ReportSubmittedEvent) -> None:
        captured_events.append(evt)

    app = create_app(settings)
    app.state.event_bus = EventBus()
    app.state.event_bus.subscribe(ReportSubmittedEvent, _collect)

    async def override_db() -> AsyncGenerator[Any, None]:
        yield session

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_app_settings] = lambda: settings
    app.dependency_overrides[get_pi_verifier] = lambda: FakePiVerifier()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Developer signs in via Pi Auth, creates org, and registers app
        dev_login = await client.post("/api/v1/auth/pi", json={"access_token": "tok_dev"})
        assert dev_login.status_code == 200
        dev_hdr = {"Cookie": f"picare_session={dev_login.cookies['picare_session']}"}

        org_res = await client.post(
            "/api/v1/orgs",
            json={"name": "PiMart Labs", "slug": "pimart-labs"},
            headers=dev_hdr,
        )
        assert org_res.status_code == 201
        org_id = org_res.json()["id"]

        app_res = await client.post(
            f"/api/v1/orgs/{org_id}/apps",
            json={
                "name": "PiMart Checkout",
                "description": "Pi commerce portal",
                "reporting_slug": "pimart-checkout",
            },
            headers=dev_hdr,
        )
        assert app_res.status_code == 201
        app_id = UUID(app_res.json()["id"])

        # 2. Platform exposes Reporting Portal metadata via /portal/{reporting_slug}
        assert app_res.json()["reporting_url"].endswith("/report/pimart-checkout")
        portal_meta = await client.get("/api/v1/portal/pimart-checkout")
        assert portal_meta.status_code == 200
        assert portal_meta.json()["name"] == "PiMart Checkout"

        # 3. Pioneer 1 signs in & submits report + PNG screenshot + sensitive info (to be redacted)
        p1_login = await client.post("/api/v1/auth/pi", json={"access_token": "tok_p1"})
        p1_hdr = {"Cookie": f"picare_session={p1_login.cookies['picare_session']}"}
        png_bytes = _make_png_bytes()

        rep1_res = await client.post(
            "/api/v1/portal/pimart-checkout/reports",
            data={
                "title": "Payment confirmation spins forever",
                "description": (
                    "Contact pioneer@example.com or 555-867-5309. "
                    "passphrase: alpha bravo charlie delta echo foxtrot "
                    "golf hotel india juliet kilo lima. Spinner hangs on checkout."
                ),
                "category": "payment",
                "steps_to_reproduce": "Tap confirm pay",
                "device_info_consented": "true",
                "device_browser_info": '{"browser":"PiBrowser"}',
            },
            files=[("screenshots", ("screen.png", png_bytes, "image/png"))],
            headers=p1_hdr,
        )
        assert rep1_res.status_code == 201
        tracking_ref_1 = rep1_res.json()["tracking_ref"]
        assert tracking_ref_1.startswith("PIC-")
        rep1_id = UUID(rep1_res.json()["id"])

        # 4. AI analysis pipeline runs with redaction & structured output
        storage = get_storage_service(settings)
        await process_submitted_report(session, rep1_id, app_id, storage, analyzer, settings)
        assert analyzer.seen_prompts
        joined_prompts = "\n".join(analyzer.seen_prompts)
        assert "pioneer@example.com" not in joined_prompts
        assert "555-867-5309" not in joined_prompts
        assert "alpha bravo charlie" not in joined_prompts

        # 5 & 6. Second Pioneer submits similar bug -> pgvector groups into same Incident
        p2_login = await client.post("/api/v1/auth/pi", json={"access_token": "tok_p2"})
        p2_hdr = {"Cookie": f"picare_session={p2_login.cookies['picare_session']}"}
        rep2_res = await client.post(
            "/api/v1/portal/pimart-checkout/reports",
            data={
                "title": "Checkout payment hangs after tap",
                "description": "Payment spinner stays stuck forever when approving.",
                "category": "payment",
                "device_info_consented": "false",
            },
            headers=p2_hdr,
        )
        assert rep2_res.status_code == 201
        rep2_id = UUID(rep2_res.json()["id"])

        await process_submitted_report(session, rep2_id, app_id, storage, analyzer, settings)
        assert len(db.incidents) == 1
        shared_incident = next(iter(db.incidents.values()))
        assert shared_incident.report_count == 2
        assert shared_incident.estimated_affected_users == 2

        # 7. Developer opens Dashboard, Workspace detail, AI facts vs hypotheses & screenshot
        dash_res = await client.get(f"/api/v1/apps/{app_id}/dashboard", headers=dev_hdr)
        assert dash_res.status_code == 200
        assert dash_res.json()["metrics"]["total_reports"] == 2
        assert dash_res.json()["metrics"]["recurring_incidents"] == 1

        detail_res = await client.get(
            f"/api/v1/apps/{app_id}/incidents/{shared_incident.id}", headers=dev_hdr
        )
        assert detail_res.status_code == 200
        detail_json = detail_res.json()
        assert len(detail_json["reports"]) == 2
        ai_inv = detail_json["reports"][0]["ai_investigation"]
        assert "Pioneer saw indefinite spinner" in ai_inv["confirmed_facts"][0]
        assert ai_inv["ai_hypotheses"][0]["cause"] == "Payment callback timeout"

        att_url = detail_json["reports"][0]["attachments"][0]["url"]
        att_res = await client.get(att_url, headers=dev_hdr)
        assert att_res.status_code == 200
        assert att_res.headers["x-content-type-options"] == "nosniff"

        # 8. Developer posts internal note & resolves incident notifying reporters
        internal_res = await client.post(
            f"/api/v1/apps/{app_id}/incidents/{shared_incident.id}/notes",
            json={"message": "Internal trace ID checked", "is_public": False},
            headers=dev_hdr,
        )
        assert internal_res.status_code == 201

        resolve_res = await client.patch(
            f"/api/v1/apps/{app_id}/incidents/{shared_incident.id}",
            json={
                "status": "resolved",
                "actual_cause": "Webhook timeout threshold was 2s.",
                "resolution_notes": "Extended timeout to 15s in release v1.2.",
                "notify_reporters": True,
            },
            headers=dev_hdr,
        )
        assert resolve_res.status_code == 200
        assert resolve_res.json()["status"] == "resolved"

        # 9. Pioneer 1 checks /track/{ref}: sees resolved + public update, hides internal note
        track_res = await client.get(f"/api/v1/reports/track/{tracking_ref_1}", headers=p1_hdr)
        assert track_res.status_code == 200
        track_json = track_res.json()
        assert track_json["status"] == "resolved"
        assert track_json["incident_summary"]["resolution_notes"] == (
            "Extended timeout to 15s in release v1.2."
        )
        messages = [fu["message"] for fu in track_json["followups"]]
        assert "Extended timeout to 15s in release v1.2." in messages
        assert "Internal trace ID checked" not in messages

        verify_res = await client.post(
            f"/api/v1/reports/track/{tracking_ref_1}/followups",
            json={"message": "Confirmed fixed in Pi Browser!", "confirm_resolved": True},
            headers=p1_hdr,
        )
        assert verify_res.status_code == 201
        assert db.reports[rep1_id].status == "verified"
