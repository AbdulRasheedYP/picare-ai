"""Tests for customer tracking endpoints, 403 ownership isolation, and follow-ups."""

import secrets
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import status
from httpx import ASGITransport, AsyncClient
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import create_app
from app.modules.identity.models import User
from app.modules.identity.service import create_session_token
from app.modules.incidents.models import Incident
from app.modules.reporting.models import IssueReport, ReportAttachment, ReportFollowup
from app.modules.tenancy.models import Application
from app.shared.config import Settings
from app.shared.database import get_db_session
from app.shared.rate_limit import rate_limiter
from app.shared.storage import LocalStorageService


def _make_png() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (12, 12), color=(20, 150, 80)).save(buf, format="PNG")
    return buf.getvalue()


class FakeTrackingDB:
    """In-memory AsyncSession simulator for customer tracking and isolation tests."""

    def __init__(self) -> None:
        self.users: dict[UUID, User] = {}
        self.apps: dict[UUID, Application] = {}
        self.incidents: dict[UUID, Incident] = {}
        self.reports: list[IssueReport] = []
        self.attachments: list[ReportAttachment] = []
        self.followups: list[ReportFollowup] = []

    def add_user(self, pi_uid: str, pi_username: str) -> User:
        user = User(
            id=uuid4(),
            pi_uid=pi_uid,
            pi_username=pi_username,
            is_active=True,
            created_at=datetime.now(UTC),
            last_login_at=datetime.now(UTC),
        )
        self.users[user.id] = user
        return user

    def add_app(self, name: str, slug: str) -> Application:
        app = Application(
            id=uuid4(),
            organization_id=uuid4(),
            name=name,
            description="Test app",
            app_identifier=f"app_{uuid4().hex[:8]}",
            reporting_slug=slug,
            is_active=True,
            settings={},
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        self.apps[app.id] = app
        return app

    def add_incident(self, app_id: UUID, inc_status: str, notes: str | None = None) -> Incident:
        inc = Incident(
            id=uuid4(),
            application_id=app_id,
            title="Checkout timeout",
            summary="Timeout on callback",
            category="payment",
            severity="critical",
            status=inc_status,
            resolution_notes=notes,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        self.incidents[inc.id] = inc
        return inc

    def add_report(
        self,
        app_id: UUID,
        reporter_id: UUID,
        tracking_ref: str,
        report_status: str = "reported",
        incident_id: UUID | None = None,
    ) -> IssueReport:
        now = datetime.now(UTC)
        rep = IssueReport(
            id=uuid4(),
            application_id=app_id,
            incident_id=incident_id,
            reporter_user_id=reporter_id,
            tracking_ref=tracking_ref,
            title="Payment spin",
            description="Checkout spinner keeps loading endlessly.",
            category="payment",
            ai_status="completed",
            status=report_status,
            created_at=now,
            updated_at=now,
        )
        self.reports.append(rep)
        return rep

    def build_session(self) -> AsyncMock:
        session = AsyncMock(spec=AsyncSession)
        now = datetime.now(UTC)

        def _add(obj: object) -> None:
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()  # type: ignore[attr-defined]
            if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
                obj.created_at = now  # type: ignore[attr-defined]
            if isinstance(obj, ReportFollowup):
                self.followups.append(obj)

        async def _execute(stmt: Any) -> MagicMock:
            result = MagicMock()
            entities = [d.get("entity") for d in stmt.column_descriptions]
            compiled = stmt.compile()
            params = compiled.params
            sql_text = str(compiled)
            rows = self._query(entities, params, sql_text)
            first_val = rows[0] if rows else None

            if "count(*)" in sql_text.lower():
                result.scalar.return_value = len(rows)
            else:
                result.scalar.return_value = first_val
            result.scalar_one_or_none.return_value = first_val
            result.all.return_value = rows
            scalars_mock = MagicMock()
            scalars_mock.all.return_value = rows
            result.scalars.return_value = scalars_mock
            return result

        session.add.side_effect = _add
        session.execute.side_effect = _execute
        return session

    def _query(self, entities: list[Any], params: dict[str, Any], sql_text: str) -> list[Any]:
        param_vals = list(params.values())

        if entities == [User]:
            for val in param_vals:
                if val in self.users:
                    return [self.users[val]]
            return []

        if "FROM applications" in sql_text:
            ids: set[UUID] = set()
            for v in param_vals:
                if isinstance(v, UUID):
                    ids.add(v)
                elif isinstance(v, list | tuple):
                    ids.update(item for item in v if isinstance(item, UUID))
            return [(a.id, a.name) for a in self.apps.values() if a.id in ids]

        if entities == [Incident]:
            inc_id, app_id = param_vals[0], param_vals[1]
            inc = self.incidents.get(inc_id)
            if inc is not None and inc.application_id == app_id:
                return [inc]
            return []

        if "FROM issue_reports" in sql_text:
            if "issue_reports.tracking_ref =" in sql_text:
                ref = param_vals[0]
                return [r for r in self.reports if r.tracking_ref == ref]
            uid = param_vals[0]
            rows = [r for r in self.reports if r.reporter_user_id == uid]
            if "issue_reports.status =" in sql_text:
                target_status = param_vals[1]
                rows = [r for r in rows if r.status == target_status]
            return sorted(rows, key=lambda r: r.created_at, reverse=True)

        if entities == [ReportAttachment]:
            if "report_attachments.id =" in sql_text:
                att_id, rep_id, app_id = param_vals[0], param_vals[1], param_vals[2]
                return [
                    a
                    for a in self.attachments
                    if a.id == att_id and a.report_id == rep_id and a.application_id == app_id
                ]
            rep_id, app_id = param_vals[0], param_vals[1]
            return [
                a for a in self.attachments if a.report_id == rep_id and a.application_id == app_id
            ]

        if entities == [ReportFollowup]:
            rep_id, app_id = param_vals[0], param_vals[1]
            return [
                f
                for f in self.followups
                if f.report_id == rep_id and f.application_id == app_id and f.is_public
            ]

        return []


@pytest.fixture(autouse=True)
def _clear_rate_limiter() -> None:
    rate_limiter.clear()


@pytest.fixture
def tracking_env(tmp_path: Path) -> tuple[FakeTrackingDB, Settings, Any]:
    db = FakeTrackingDB()
    settings = Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key=secrets.token_urlsafe(32),
        local_upload_dir=str(tmp_path),
    )
    app = create_app(settings)
    session = db.build_session()

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_db_session] = override_db
    return db, settings, app


def _auth_headers(user: User, settings: Settings) -> dict[str, str]:
    token = create_session_token(user.id, user.pi_uid, settings)
    return {"Authorization": f"Bearer {token}"}


async def test_my_reports_and_tracked_detail_hides_internal_notes(
    tracking_env: tuple[FakeTrackingDB, Settings, Any],
    tmp_path: Path,
) -> None:
    """Owner lists own reports, tracks details, downloads image, and never sees internal notes."""
    db, settings, app = tracking_env
    pioneer = db.add_user("pi_1", "pioneer_one")
    other = db.add_user("pi_2", "pioneer_two")
    app1 = db.add_app("PiMart", "pimart")
    inc = db.add_incident(app1.id, "in_progress", notes="Deploying fix tonight.")
    rep1 = db.add_report(
        app1.id,
        pioneer.id,
        "PIC-2026-000001",
        report_status="in_progress",
        incident_id=inc.id,
    )
    db.add_report(app1.id, other.id, "PIC-2026-000002")

    storage = LocalStorageService(str(tmp_path))
    png_bytes = _make_png()
    key = f"apps/{app1.id}/reports/{rep1.id}/sample.png"
    await storage.save_bytes(key, png_bytes)
    att = ReportAttachment(
        id=uuid4(),
        report_id=rep1.id,
        application_id=app1.id,
        storage_key=key,
        mime_type="image/png",
        file_size_bytes=len(png_bytes),
        exif_stripped=True,
        created_at=datetime.now(UTC),
    )
    db.attachments.append(att)

    db.followups.append(
        ReportFollowup(
            id=uuid4(),
            report_id=rep1.id,
            application_id=app1.id,
            author_user_id=uuid4(),
            author_role="developer",
            message="Public update: fix in progress.",
            is_public=True,
            created_at=datetime.now(UTC),
        )
    )
    db.followups.append(
        ReportFollowup(
            id=uuid4(),
            report_id=rep1.id,
            application_id=app1.id,
            author_user_id=uuid4(),
            author_role="developer",
            message="INTERNAL SECRET NOTE: stacktrace details",
            is_public=False,
            created_at=datetime.now(UTC),
        )
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        my_res = await client.get("/api/v1/reports/my", headers=_auth_headers(pioneer, settings))
        assert my_res.status_code == status.HTTP_200_OK
        assert my_res.json()["pagination"]["total_items"] == 1
        assert my_res.json()["items"][0]["application_name"] == "PiMart"
        assert my_res.json()["items"][0]["tracking_ref"] == "PIC-2026-000001"

        track_res = await client.get(
            "/api/v1/reports/track/PIC-2026-000001",
            headers=_auth_headers(pioneer, settings),
        )
        assert track_res.status_code == status.HTTP_200_OK
        body = track_res.json()
        assert body["incident_summary"]["status"] == "in_progress"
        assert body["incident_summary"]["resolution_notes"] == "Deploying fix tonight."
        assert len(body["followups"]) == 1
        assert "INTERNAL SECRET NOTE" not in body["followups"][0]["message"]

        att_url = body["attachments"][0]["url"]
        att_res = await client.get(att_url, headers=_auth_headers(pioneer, settings))
        assert att_res.status_code == status.HTTP_200_OK
        assert att_res.content == png_bytes
        assert att_res.headers.get("x-content-type-options") == "nosniff"


async def test_other_user_gets_403_on_tracking_attachment_and_followup(
    tracking_env: tuple[FakeTrackingDB, Settings, Any],
) -> None:
    """Negative customer ownership test: Pioneer B gets 403 on Pioneer A's report."""
    db, settings, app = tracking_env
    owner = db.add_user("pi_own", "owner_pioneer")
    intruder = db.add_user("pi_int", "intruder_pioneer")
    app1 = db.add_app("PiMart", "pimart")
    rep = db.add_report(app1.id, owner.id, "PIC-2026-000010")
    att_id = uuid4()
    db.attachments.append(
        ReportAttachment(
            id=att_id,
            report_id=rep.id,
            application_id=app1.id,
            storage_key="apps/x/y/z.png",
            mime_type="image/png",
            file_size_bytes=10,
            exif_stripped=True,
            created_at=datetime.now(UTC),
        )
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        assert (
            await client.get(
                "/api/v1/reports/track/PIC-2026-000010",
                headers=_auth_headers(intruder, settings),
            )
        ).status_code == status.HTTP_403_FORBIDDEN

        assert (
            await client.get(
                f"/api/v1/reports/track/PIC-2026-000010/attachments/{att_id}",
                headers=_auth_headers(intruder, settings),
            )
        ).status_code == status.HTTP_403_FORBIDDEN

        assert (
            await client.post(
                "/api/v1/reports/track/PIC-2026-000010/followups",
                json={"message": "Trying to spoof comment"},
                headers=_auth_headers(intruder, settings),
            )
        ).status_code == status.HTTP_403_FORBIDDEN


async def test_customer_followup_and_confirm_resolved_workflow(
    tracking_env: tuple[FakeTrackingDB, Settings, Any],
) -> None:
    """Reporter can add followups and verify resolution only once marked resolved."""
    db, settings, app = tracking_env
    pioneer = db.add_user("pi_rep", "rep_pioneer")
    app1 = db.add_app("PiMart", "pimart")
    rep = db.add_report(app1.id, pioneer.id, "PIC-2026-000020", report_status="in_progress")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Cannot confirm resolution while still in_progress
        early_confirm = await client.post(
            "/api/v1/reports/track/PIC-2026-000020/followups",
            json={"message": "Fixed?", "confirm_resolved": True},
            headers=_auth_headers(pioneer, settings),
        )
        assert early_confirm.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert early_confirm.json()["error"]["code"] == "CANNOT_VERIFY_UNRESOLVED"

        # Normal followup succeeds
        fu_res = await client.post(
            "/api/v1/reports/track/PIC-2026-000020/followups",
            json={"message": "Still reproduces on Pi Browser v1.9", "confirm_resolved": False},
            headers=_auth_headers(pioneer, settings),
        )
        assert fu_res.status_code == status.HTTP_201_CREATED
        assert fu_res.json()["author_role"] == "reporter"

        # Once developer resolves, customer can confirm_resolved -> verified
        rep.status = "resolved"
        confirm_res = await client.post(
            "/api/v1/reports/track/PIC-2026-000020/followups",
            json={"message": "Confirmed working now, thank you!", "confirm_resolved": True},
            headers=_auth_headers(pioneer, settings),
        )
        assert confirm_res.status_code == status.HTTP_201_CREATED
        assert rep.status == "verified"
