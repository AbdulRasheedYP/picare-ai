"""Unit and API tests for Sprint 4 Developer Dashboard, resolution, and duplicate decisions."""

import secrets
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.modules.audit.models import AuditLog
from app.modules.identity.contracts import get_app_settings
from app.modules.identity.models import User
from app.modules.identity.service import create_session_token
from app.modules.incidents.models import Incident
from app.modules.intelligence.models import AIInvestigation
from app.modules.reporting.models import IssueReport, ReportAttachment, ReportFollowup
from app.modules.tenancy.models import Application, Organization, OrganizationMember
from app.shared.config import Settings
from app.shared.database import get_db_session


def _extract_param_uuids(params: dict[str, Any]) -> set[UUID]:
    """Collect scalar UUIDs and UUIDs inside list/tuple parameters from a compiled query."""
    found: set[UUID] = set()
    for value in params.values():
        if isinstance(value, UUID):
            found.add(value)
        elif isinstance(value, list | tuple):
            for item in value:
                if isinstance(item, UUID):
                    found.add(item)
    return found


class FakeDashboardDB:
    """In-memory AsyncSession simulator supporting tenancy, reporting, AI, and incidents."""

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

    def build_session(self) -> AsyncMock:
        """Create an AsyncMock session wired to in-memory collections."""
        session = AsyncMock()
        now = datetime.now(UTC)

        def add_obj(obj: Any) -> None:
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()
            if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
                obj.created_at = now
            if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
                obj.updated_at = now

            if isinstance(obj, AuditLog):
                self.audit_logs.append(obj)
            elif isinstance(obj, Incident):
                self.incidents[obj.id] = obj
            elif isinstance(obj, IssueReport):
                self.reports[obj.id] = obj
            elif isinstance(obj, ReportAttachment):
                self.attachments[obj.id] = obj
            elif isinstance(obj, ReportFollowup):
                self.followups[obj.id] = obj

        session.add = MagicMock(side_effect=add_obj)
        session.flush = AsyncMock()
        session.commit = AsyncMock()
        session.refresh = AsyncMock()

        async def execute(stmt: Any) -> MagicMock:
            res = MagicMock()
            compiled = stmt.compile()
            sql_text = str(compiled)
            sql_lower = sql_text.lower()
            params: dict[str, Any] = dict(compiled.params)
            entities = [d.get("entity") for d in stmt.column_descriptions]
            col_names = [d.get("name") for d in stmt.column_descriptions]
            all_uuids = _extract_param_uuids(params)

            if User in entities:
                matched = next((u for u in self.users.values() if u.id in all_uuids), None)
                res.scalar_one_or_none.return_value = matched
                return res

            if Application in entities:
                matched_app = next((a for a in self.apps.values() if a.id in all_uuids), None)
                res.scalar_one_or_none.return_value = matched_app
                return res

            if OrganizationMember in entities:
                member = next(
                    (
                        m
                        for m in self.members.values()
                        if m.organization_id in all_uuids and m.user_id in all_uuids
                    ),
                    None,
                )
                res.scalar_one_or_none.return_value = member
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
                rows = [
                    (r.incident_id,)
                    for r in self.reports.values()
                    if (app_id is None or r.application_id == app_id)
                    and r.duplicate_review_status == "needs_review"
                    and r.incident_id is not None
                ]
                res.all.return_value = rows
                return res

            if Incident in entities:
                matched_incidents = self._query_incidents(sql_lower, params, all_uuids)
                res.scalar_one_or_none.return_value = (
                    matched_incidents[0] if matched_incidents else None
                )
                res.scalars.return_value.all.return_value = matched_incidents
                return res

            if IssueReport in entities:
                matched_reports = self._query_reports(sql_lower, all_uuids)
                res.scalar_one_or_none.return_value = (
                    matched_reports[0] if matched_reports else None
                )
                res.scalars.return_value.all.return_value = matched_reports
                return res

            if ReportAttachment in entities:
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                matched_atts = [
                    a
                    for a in self.attachments.values()
                    if (app_id is None or a.application_id == app_id)
                    and (a.id in all_uuids or a.report_id in all_uuids)
                ]
                res.scalar_one_or_none.return_value = matched_atts[0] if matched_atts else None
                res.scalars.return_value.all.return_value = matched_atts
                return res

            if ReportFollowup in entities:
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                matched_fus = sorted(
                    [
                        f
                        for f in self.followups.values()
                        if (app_id is None or f.application_id == app_id)
                        and f.report_id in all_uuids
                    ],
                    key=lambda item: item.created_at,
                )
                res.scalars.return_value.all.return_value = matched_fus
                return res

            if AIInvestigation in entities:
                app_id = next((uid for uid in all_uuids if uid in self.apps), None)
                matched_invs = [
                    inv
                    for inv in self.investigations.values()
                    if (app_id is None or inv.application_id == app_id)
                    and inv.report_id in all_uuids
                ]
                res.scalars.return_value.all.return_value = matched_invs
                return res

            return res

        session.execute.side_effect = execute
        return session

    def _query_incidents(
        self,
        sql_lower: str,
        params: dict[str, Any],
        all_uuids: set[UUID],
    ) -> list[Incident]:
        app_id = next((uid for uid in all_uuids if uid in self.apps), None)
        rows = [
            inc for inc in self.incidents.values() if app_id is None or inc.application_id == app_id
        ]

        if "incidents.id =" in sql_lower:
            inc_id = next((uid for uid in all_uuids if uid != app_id), None)
            rows = [inc for inc in rows if inc.id == inc_id]
        elif "incidents.id in" in sql_lower:
            id_pool = {uid for uid in all_uuids if uid != app_id}
            rows = [inc for inc in rows if inc.id in id_pool]

        status_values: list[str] = []
        severity_values: list[str] = []
        for key, value in params.items():
            if key.startswith("status_") and isinstance(value, list):
                status_values.extend(value)
            elif key.startswith("severity_") and isinstance(value, list):
                severity_values.extend(value)
            elif key.startswith("category_") and isinstance(value, str):
                rows = [inc for inc in rows if inc.category == value]
            elif key.startswith("title_") and isinstance(value, str):
                term = value.strip("%").lower()
                rows = [
                    inc for inc in rows if term in inc.title.lower() or term in inc.summary.lower()
                ]

        if status_values:
            rows = [inc for inc in rows if inc.status in status_values]
        if severity_values:
            rows = [inc for inc in rows if inc.severity in severity_values]

        severity_order = {"critical": 4, "high": 3, "medium": 2, "low": 1}
        if "case when" in sql_lower:
            rows.sort(key=lambda inc: severity_order.get(inc.severity, 0), reverse=True)
        elif "incidents.report_count desc" in sql_lower:
            rows.sort(key=lambda inc: inc.report_count, reverse=True)
        elif "incidents.updated_at desc" in sql_lower:
            rows.sort(key=lambda inc: inc.updated_at, reverse=True)
        else:
            rows.sort(key=lambda inc: inc.created_at, reverse=True)
        return rows

    def _query_reports(self, sql_lower: str, all_uuids: set[UUID]) -> list[IssueReport]:
        app_id = next((uid for uid in all_uuids if uid in self.apps), None)
        rows = [r for r in self.reports.values() if app_id is None or r.application_id == app_id]
        if "issue_reports.id =" in sql_lower:
            rep_id = next((uid for uid in all_uuids if uid != app_id), None)
            rows = [r for r in rows if r.id == rep_id]
        elif "issue_reports.incident_id =" in sql_lower:
            inc_id = next((uid for uid in all_uuids if uid != app_id), None)
            rows = [r for r in rows if r.incident_id == inc_id]
        rows.sort(key=lambda r: r.created_at)
        return rows


def _make_settings(tmp_path: Any) -> Settings:
    return Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key=secrets.token_urlsafe(32),
        local_upload_dir=str(tmp_path),
    )


def _seed_workspace(tmp_path: Any) -> dict[str, Any]:
    """Create two tenants (App 1 & App 2), users, incidents, reports, AI output, and image."""
    db = FakeDashboardDB()
    now = datetime.now(UTC)

    dev_user = User(id=uuid4(), pi_uid="pi-dev-1", pi_username="alice_dev", is_active=True)
    viewer_user = User(id=uuid4(), pi_uid="pi-viewer-1", pi_username="bob_viewer", is_active=True)
    other_owner = User(id=uuid4(), pi_uid="pi-other-1", pi_username="eve_owner", is_active=True)
    pioneer_a = User(id=uuid4(), pi_uid="pi-cust-a", pi_username="pioneer_a", is_active=True)
    pioneer_b = User(id=uuid4(), pi_uid="pi-cust-b", pi_username="pioneer_b", is_active=True)
    for u in (dev_user, viewer_user, other_owner, pioneer_a, pioneer_b):
        db.users[u.id] = u

    org1 = Organization(id=uuid4(), name="Org One", slug="org-one", owner_user_id=dev_user.id)
    org2 = Organization(id=uuid4(), name="Org Two", slug="org-two", owner_user_id=other_owner.id)
    db.orgs[org1.id] = org1
    db.orgs[org2.id] = org2

    m1 = OrganizationMember(id=uuid4(), organization_id=org1.id, user_id=dev_user.id, role="owner")
    m2 = OrganizationMember(
        id=uuid4(), organization_id=org1.id, user_id=viewer_user.id, role="viewer"
    )
    m3 = OrganizationMember(
        id=uuid4(), organization_id=org2.id, user_id=other_owner.id, role="owner"
    )
    for m in (m1, m2, m3):
        db.members[m.id] = m

    app1 = Application(
        id=uuid4(),
        organization_id=org1.id,
        name="PiWallet",
        app_identifier="piwallet",
        reporting_slug="piwallet",
        is_active=True,
    )
    app2 = Application(
        id=uuid4(),
        organization_id=org2.id,
        name="OtherApp",
        app_identifier="otherapp",
        reporting_slug="otherapp",
        is_active=True,
    )
    db.apps[app1.id] = app1
    db.apps[app2.id] = app2

    inc_pay = Incident(
        id=uuid4(),
        application_id=app1.id,
        title="Checkout Pi payment timeout",
        summary="Payment callback timed out during checkout approval.",
        category="payment",
        severity="critical",
        severity_overridden=False,
        status="under_review",
        report_count=2,
        estimated_affected_users=2,
        centroid_embedding=[1.0] * 768,
        created_at=now - timedelta(hours=2),
        updated_at=now - timedelta(minutes=5),
    )
    inc_ui = Incident(
        id=uuid4(),
        application_id=app1.id,
        title="Dark mode button misalignment",
        summary="Settings button clipped on small screens.",
        category="ui_ux",
        severity="low",
        severity_overridden=False,
        status="resolved",
        report_count=1,
        estimated_affected_users=1,
        centroid_embedding=[0.0, 1.0] + [0.0] * 766,
        resolved_at=now - timedelta(hours=1),
        created_at=now - timedelta(hours=4),
        updated_at=now - timedelta(hours=1),
    )
    inc_other = Incident(
        id=uuid4(),
        application_id=app2.id,
        title="Other app crash",
        summary="Crash in tenant 2",
        category="crash",
        severity="high",
        severity_overridden=False,
        status="under_review",
        report_count=1,
        estimated_affected_users=1,
        centroid_embedding=[1.0] * 768,
        created_at=now,
        updated_at=now,
    )
    for inc in (inc_pay, inc_ui, inc_other):
        db.incidents[inc.id] = inc

    rep1 = IssueReport(
        id=uuid4(),
        application_id=app1.id,
        incident_id=inc_pay.id,
        reporter_user_id=pioneer_a.id,
        tracking_ref="PIC-9001",
        title="Checkout payment hangs",
        description="Spinner keeps loading on approval screen",
        category="payment",
        ai_status="completed",
        duplicate_confidence=0.95,
        duplicate_review_status="auto_linked",
        embedding=[1.0] * 768,
        status="under_review",
        created_at=now - timedelta(hours=2),
        updated_at=now - timedelta(hours=2),
    )
    rep2 = IssueReport(
        id=uuid4(),
        application_id=app1.id,
        incident_id=inc_pay.id,
        reporter_user_id=pioneer_b.id,
        tracking_ref="PIC-9002",
        title="Wallet payment stuck on confirm",
        description="Confirmation modal never finishes",
        category="payment",
        ai_status="completed",
        duplicate_confidence=0.79,
        duplicate_review_status="needs_review",
        embedding=[0.9] * 768,
        status="under_review",
        created_at=now - timedelta(hours=1),
        updated_at=now - timedelta(hours=1),
    )
    rep_ui = IssueReport(
        id=uuid4(),
        application_id=app1.id,
        incident_id=inc_ui.id,
        reporter_user_id=pioneer_a.id,
        tracking_ref="PIC-9003",
        title="Settings button clipped",
        description="Clipped on 375px screen",
        category="ui_ux",
        ai_status="completed",
        duplicate_confidence=0.9,
        duplicate_review_status="confirmed",
        embedding=[0.0, 1.0] + [0.0] * 766,
        status="resolved",
        created_at=now - timedelta(hours=4),
        updated_at=now - timedelta(hours=4),
    )
    rep_other = IssueReport(
        id=uuid4(),
        application_id=app2.id,
        incident_id=inc_other.id,
        reporter_user_id=other_owner.id,
        tracking_ref="PIC-9999",
        title="Tenant 2 issue",
        description="Tenant 2 desc",
        category="crash",
        ai_status="completed",
        duplicate_review_status="confirmed",
        status="under_review",
        created_at=now,
        updated_at=now,
    )
    for rep in (rep1, rep2, rep_ui, rep_other):
        db.reports[rep.id] = rep

    att_file = tmp_path / "screen1.png"
    att_file.write_bytes(b"\x89PNG\r\n\x1a\nfakepng")
    att1 = ReportAttachment(
        id=uuid4(),
        report_id=rep1.id,
        application_id=app1.id,
        storage_key="screen1.png",
        mime_type="image/png",
        file_size_bytes=16,
        exif_stripped=True,
        created_at=now,
    )
    att_other = ReportAttachment(
        id=uuid4(),
        report_id=rep_other.id,
        application_id=app2.id,
        storage_key="other.png",
        mime_type="image/png",
        file_size_bytes=10,
        exif_stripped=True,
        created_at=now,
    )
    db.attachments[att1.id] = att1
    db.attachments[att_other.id] = att_other

    inv1 = AIInvestigation(
        id=uuid4(),
        report_id=rep1.id,
        application_id=app1.id,
        structured_summary="Checkout approval callback timed out.",
        confirmed_facts=["Checkout hangs after clicking Pay"],
        missing_information=["Pi SDK network timeout duration"],
        ai_hypotheses=[
            {"title": "Callback timeout", "likelihood": "high", "reasoning": "Matches hang"}
        ],
        recommended_severity="critical",
        severity_reasoning="Blocks user payments",
        debugging_steps=["Inspect payment approval handler timeout"],
        potential_solutions=["Add explicit timeout retry UI"],
        verification_checklist=["Verify payment settles cleanly"],
        model_name="gemini-2.5-flash",
        prompt_version="v1",
        created_at=now,
    )
    db.investigations[inv1.id] = inv1

    return {
        "db": db,
        "settings": _make_settings(tmp_path),
        "dev_user": dev_user,
        "viewer_user": viewer_user,
        "other_owner": other_owner,
        "app1": app1,
        "app2": app2,
        "inc_pay": inc_pay,
        "inc_ui": inc_ui,
        "inc_other": inc_other,
        "rep1": rep1,
        "rep2": rep2,
        "att1": att1,
        "att_other": att_other,
    }


def _mount_test_app(seed: dict[str, Any]) -> Any:
    app = create_app(seed["settings"])
    session = seed["db"].build_session()

    async def override_db() -> AsyncGenerator[Any, None]:
        yield session

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_app_settings] = lambda: seed["settings"]
    return app


def _auth_header(user: User, settings: Settings) -> dict[str, str]:
    token = create_session_token(user.id, user.pi_uid, settings)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_dashboard_metrics_filters_and_incident_workspace(tmp_path: Any) -> None:
    """Dashboard returns KPI metrics, filtered lists, workspace detail, and attachments."""
    seed = _seed_workspace(tmp_path)
    app = _mount_test_app(seed)
    headers = _auth_header(seed["dev_user"], seed["settings"])
    app1_id = seed["app1"].id
    inc_pay_id = seed["inc_pay"].id

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        dash_res = await client.get(f"/api/v1/apps/{app1_id}/dashboard", headers=headers)
        assert dash_res.status_code == 200
        dash = dash_res.json()
        assert dash["metrics"] == {
            "total_reports": 3,
            "open_incidents": 1,
            "critical_high_incidents": 1,
            "recurring_incidents": 1,
            "needs_duplicate_review": 1,
            "total_estimated_affected_users": 2,
        }
        assert dash["by_category"] == {"payment": 2, "ui_ux": 1}
        assert dash["recent_incidents"][0]["needs_duplicate_review"] is True

        list_res = await client.get(
            f"/api/v1/apps/{app1_id}/incidents",
            params={
                "status": "under_review",
                "needs_review": "true",
                "q": "timeout",
                "sort": "severity",
            },
            headers=headers,
        )
        assert list_res.status_code == 200
        list_body = list_res.json()
        assert list_body["pagination"]["total_items"] == 1
        assert list_body["items"][0]["id"] == str(inc_pay_id)

        detail_res = await client.get(
            f"/api/v1/apps/{app1_id}/incidents/{inc_pay_id}",
            headers=headers,
        )
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert len(detail["reports"]) == 2
        att_url = detail["reports"][0]["attachments"][0]["url"]
        assert att_url == f"/api/v1/apps/{app1_id}/attachments/{seed['att1'].id}"
        assert detail["reports"][0]["ai_investigation"]["recommended_severity"] == "critical"

        att_res = await client.get(att_url, headers=headers)
        assert att_res.status_code == 200
        assert att_res.content == b"\x89PNG\r\n\x1a\nfakepng"
        assert att_res.headers["x-content-type-options"] == "nosniff"

        cross_att = await client.get(
            f"/api/v1/apps/{app1_id}/attachments/{seed['att_other'].id}",
            headers=headers,
        )
        assert cross_att.status_code == 404


@pytest.mark.asyncio
async def test_incident_resolution_sync_notes_and_audit(tmp_path: Any) -> None:
    """Resolving incident syncs reports, notifies reporters, and records audit logs."""
    seed = _seed_workspace(tmp_path)
    app = _mount_test_app(seed)
    headers = _auth_header(seed["dev_user"], seed["settings"])
    app1_id = seed["app1"].id
    inc_pay_id = seed["inc_pay"].id

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        patch_res = await client.patch(
            f"/api/v1/apps/{app1_id}/incidents/{inc_pay_id}",
            json={
                "status": "resolved",
                "severity": "high",
                "actual_cause": "Upstream payment webhook retry timeout was 2s.",
                "resolution_notes": "Increased timeout to 15s and added idempotent retry.",
                "notify_reporters": True,
            },
            headers=headers,
        )
        assert patch_res.status_code == 200
        updated = patch_res.json()
        assert updated["status"] == "resolved"
        assert updated["severity"] == "high"
        assert updated["severity_overridden"] is True
        assert updated["resolved_at"] is not None

        assert seed["rep1"].status == "resolved"
        assert seed["rep2"].status == "resolved"
        public_notes = [fu for fu in seed["db"].followups.values() if fu.is_public]
        assert len(public_notes) == 2

        internal_note_res = await client.post(
            f"/api/v1/apps/{app1_id}/incidents/{inc_pay_id}/notes",
            json={"message": "Internal stacktrace pointer saved.", "is_public": False},
            headers=headers,
        )
        assert internal_note_res.status_code == 201
        assert internal_note_res.json()["reports_updated"] == 1
        assert internal_note_res.json()["is_public"] is False

        public_note_res = await client.post(
            f"/api/v1/apps/{app1_id}/incidents/{inc_pay_id}/notes",
            json={"message": "Fix deployed to v2.4.1!", "is_public": True},
            headers=headers,
        )
        assert public_note_res.status_code == 201
        assert public_note_res.json()["reports_updated"] == 2

    assert any(log.action == "incident.resolved" for log in seed["db"].audit_logs)


@pytest.mark.asyncio
async def test_duplicate_confirm_split_and_merge_workflows(tmp_path: Any) -> None:
    """Confirm, split_new, and merge_into adjust counts, review flags, and audit logs."""
    seed = _seed_workspace(tmp_path)
    app = _mount_test_app(seed)
    headers = _auth_header(seed["dev_user"], seed["settings"])
    app1_id = seed["app1"].id
    rep2_id = seed["rep2"].id
    inc_pay = seed["inc_pay"]
    inc_ui = seed["inc_ui"]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        confirm_res = await client.post(
            f"/api/v1/apps/{app1_id}/reports/{rep2_id}/duplicate-decision",
            json={"decision": "confirm"},
            headers=headers,
        )
        assert confirm_res.status_code == 200
        assert confirm_res.json()["duplicate_review_status"] == "confirmed"

        split_res = await client.post(
            f"/api/v1/apps/{app1_id}/reports/{rep2_id}/duplicate-decision",
            json={"decision": "split_new"},
            headers=headers,
        )
        assert split_res.status_code == 200
        split_body = split_res.json()
        split_inc_id = UUID(split_body["incident_id"])
        assert split_body["duplicate_review_status"] == "split"
        assert split_inc_id != inc_pay.id
        assert inc_pay.report_count == 1
        assert inc_pay.estimated_affected_users == 1

        merge_res = await client.post(
            f"/api/v1/apps/{app1_id}/reports/{rep2_id}/duplicate-decision",
            json={"decision": "merge_into", "target_incident_id": str(inc_ui.id)},
            headers=headers,
        )
        assert merge_res.status_code == 200
        assert merge_res.json()["incident_id"] == str(inc_ui.id)
        assert merge_res.json()["duplicate_review_status"] == "confirmed"
        assert inc_ui.report_count == 2
        assert inc_ui.estimated_affected_users == 2

        cross_merge = await client.post(
            f"/api/v1/apps/{app1_id}/reports/{rep2_id}/duplicate-decision",
            json={"decision": "merge_into", "target_incident_id": str(seed["inc_other"].id)},
            headers=headers,
        )
        assert cross_merge.status_code == 404

    actions = [log.action for log in seed["db"].audit_logs]
    assert "duplicate.confirmed" in actions
    assert "duplicate.split" in actions
    assert "duplicate.merged" in actions


@pytest.mark.asyncio
async def test_viewer_rbac_and_cross_tenant_403_isolation(tmp_path: Any) -> None:
    """Viewers cannot mutate incidents; non-members receive 403 across all app routes."""
    seed = _seed_workspace(tmp_path)
    app = _mount_test_app(seed)
    viewer_headers = _auth_header(seed["viewer_user"], seed["settings"])
    other_headers = _auth_header(seed["other_owner"], seed["settings"])
    app1_id = seed["app1"].id
    inc_pay_id = seed["inc_pay"].id
    rep1_id = seed["rep1"].id
    att1_id = seed["att1"].id

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        assert (
            await client.get(f"/api/v1/apps/{app1_id}/dashboard", headers=viewer_headers)
        ).status_code == 200
        assert (
            await client.patch(
                f"/api/v1/apps/{app1_id}/incidents/{inc_pay_id}",
                json={"status": "closed"},
                headers=viewer_headers,
            )
        ).status_code == 403
        assert (
            await client.post(
                f"/api/v1/apps/{app1_id}/incidents/{inc_pay_id}/notes",
                json={"message": "No write access", "is_public": False},
                headers=viewer_headers,
            )
        ).status_code == 403
        assert (
            await client.post(
                f"/api/v1/apps/{app1_id}/reports/{rep1_id}/duplicate-decision",
                json={"decision": "confirm"},
                headers=viewer_headers,
            )
        ).status_code == 403

        cross_tenant_calls = [
            client.get(f"/api/v1/apps/{app1_id}/dashboard", headers=other_headers),
            client.get(f"/api/v1/apps/{app1_id}/incidents", headers=other_headers),
            client.get(f"/api/v1/apps/{app1_id}/incidents/{inc_pay_id}", headers=other_headers),
            client.get(f"/api/v1/apps/{app1_id}/attachments/{att1_id}", headers=other_headers),
            client.patch(
                f"/api/v1/apps/{app1_id}/incidents/{inc_pay_id}",
                json={"status": "resolved"},
                headers=other_headers,
            ),
            client.post(
                f"/api/v1/apps/{app1_id}/incidents/{inc_pay_id}/notes",
                json={"message": "Forbidden", "is_public": True},
                headers=other_headers,
            ),
            client.post(
                f"/api/v1/apps/{app1_id}/reports/{rep1_id}/duplicate-decision",
                json={"decision": "split_new"},
                headers=other_headers,
            ),
        ]
        for coro in cross_tenant_calls:
            resp = await coro
            assert resp.status_code == 403
            assert resp.json()["error"]["code"] == "FORBIDDEN_APP_ACCESS"
