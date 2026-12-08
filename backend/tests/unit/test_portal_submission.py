"""Tests for customer Reporting Portal metadata, submission, consent, and upload security."""

import json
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
from app.modules.reporting.contracts import ReportSubmittedEvent
from app.modules.reporting.models import IssueReport, ReportAttachment
from app.modules.tenancy.models import Application
from app.shared.config import Settings
from app.shared.database import get_db_session
from app.shared.events import EventBus
from app.shared.rate_limit import rate_limiter
from app.shared.storage import LocalStorageService


def _make_png() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (16, 16), color=(10, 90, 180)).save(buf, format="PNG")
    return buf.getvalue()


class FakePortalDB:
    """In-memory AsyncSession simulator for portal metadata and submission tests."""

    def __init__(self) -> None:
        self.users: dict[UUID, User] = {}
        self.apps: dict[str, Application] = {}
        self.reports: list[IssueReport] = []
        self.attachments: list[ReportAttachment] = []
        self._seq = 0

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

    def add_app(self, slug: str, is_active: bool = True) -> Application:
        app = Application(
            id=uuid4(),
            organization_id=uuid4(),
            name="PiMart Checkout",
            description="Storefront checkout",
            app_identifier="app_1234abcd",
            reporting_slug=slug,
            is_active=is_active,
            settings={
                "allowed_categories": ["payment", "auth", "ui_ux"],
                "collect_device_info_prompt": True,
            },
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        self.apps[slug] = app
        return app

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
            if isinstance(obj, IssueReport):
                self.reports.append(obj)
            elif isinstance(obj, ReportAttachment):
                self.attachments.append(obj)

        async def _execute(stmt: Any) -> MagicMock:
            result = MagicMock()
            stmt_text = str(stmt)
            if "tracking_ref_seq" in stmt_text:
                self._seq += 1
                result.scalar.return_value = self._seq
                return result

            entities = [d.get("entity") for d in stmt.column_descriptions]
            params = list(stmt.compile().params.values())
            found: Any = None
            if entities == [User]:
                for val in params:
                    if val in self.users:
                        found = self.users[val]
                        break
            elif entities == [Application]:
                for val in params:
                    if isinstance(val, str) and val in self.apps:
                        found = self.apps[val]
                        break
            result.scalar_one_or_none.return_value = found
            return result

        session.add.side_effect = _add
        session.execute.side_effect = _execute
        return session


@pytest.fixture(autouse=True)
def _clear_rate_limiter() -> None:
    rate_limiter.clear()


@pytest.fixture
def portal_env(tmp_path: Path) -> tuple[FakePortalDB, Settings, Any, list[ReportSubmittedEvent]]:
    db = FakePortalDB()
    settings = Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key=secrets.token_urlsafe(32),
        local_upload_dir=str(tmp_path),
    )
    app = create_app(settings)
    app.state.event_bus = EventBus()
    session = db.build_session()
    published_events: list[ReportSubmittedEvent] = []

    async def capture_event(event: ReportSubmittedEvent) -> None:
        published_events.append(event)

    app.state.event_bus.subscribe(ReportSubmittedEvent, capture_event)

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_db_session] = override_db
    return db, settings, app, published_events


def _auth_headers(user: User, settings: Settings) -> dict[str, str]:
    token = create_session_token(user.id, user.pi_uid, settings)
    return {"Authorization": f"Bearer {token}"}


async def test_get_portal_metadata_states(
    portal_env: tuple[FakePortalDB, Settings, Any, list[ReportSubmittedEvent]],
) -> None:
    """GET /portal/{slug} returns app metadata, 404 when missing, 403 when paused."""
    db, _settings, app, _events = portal_env
    db.add_app("pimart", is_active=True)
    db.add_app("paused-app", is_active=False)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        ok_res = await client.get("/api/v1/portal/pimart")
        assert ok_res.status_code == status.HTTP_200_OK
        assert ok_res.json()["name"] == "PiMart Checkout"
        assert ok_res.json()["allowed_categories"] == ["payment", "auth", "ui_ux"]

        missing_res = await client.get("/api/v1/portal/unknown-app")
        assert missing_res.status_code == status.HTTP_404_NOT_FOUND

        paused_res = await client.get("/api/v1/portal/paused-app")
        assert paused_res.status_code == status.HTTP_403_FORBIDDEN
        assert paused_res.json()["error"]["code"] == "PORTAL_DISABLED"


async def test_submit_report_with_screenshots_and_event_dispatch(
    portal_env: tuple[FakePortalDB, Settings, Any, list[ReportSubmittedEvent]],
    tmp_path: Path,
) -> None:
    """Authenticated Pioneer submits report with screenshots, persists files, emits event."""
    db, settings, app, events = portal_env
    db.add_app("pimart")
    pioneer = db.add_user("pi_reporter_1", "pioneer_1")
    png_bytes = _make_png()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/portal/pimart/reports",
            headers=_auth_headers(pioneer, settings),
            data={
                "title": "Payment spins on checkout",
                "description": "After approving Pi payment, spinner never finishes on step 3.",
                "category": "payment",
                "steps_to_reproduce": "1. Open cart\n2. Click Pay with Pi",
                "device_info_consented": "true",
                "device_browser_info": json.dumps({"browser": "Pi Browser", "os": "Android"}),
            },
            files=[
                ("screenshots", ("screen1.png", png_bytes, "image/png")),
                ("screenshots", ("screen2.png", png_bytes, "image/png")),
            ],
        )

    assert res.status_code == status.HTTP_201_CREATED
    body = res.json()
    assert body["tracking_ref"].startswith("PIC-")
    assert body["status"] == "reported"
    assert body["ai_status"] == "pending"

    assert len(db.reports) == 1
    assert db.reports[0].device_browser_info == {"browser": "Pi Browser", "os": "Android"}
    assert len(db.attachments) == 2

    storage = LocalStorageService(str(tmp_path))
    for att in db.attachments:
        assert "screen" not in att.storage_key
        stored = await storage.read_bytes(att.storage_key)
        assert len(stored) > 0

    assert len(events) == 1
    assert events[0].report_id == db.reports[0].id


async def test_submit_rejects_unauthenticated_spoofed_and_excess_files(
    portal_env: tuple[FakePortalDB, Settings, Any, list[ReportSubmittedEvent]],
) -> None:
    """Unauthenticated requests, spoofed images, >3 files, and non-consented metadata fail/drop."""
    db, settings, app, _events = portal_env
    db.add_app("pimart")
    pioneer = db.add_user("pi_reporter_2", "pioneer_2")
    png_bytes = _make_png()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        unauth = await client.post(
            "/api/v1/portal/pimart/reports",
            data={
                "title": "Payment spins on checkout",
                "description": "After approving Pi payment, spinner never finishes on step 3.",
                "category": "payment",
            },
        )
        assert unauth.status_code == status.HTTP_401_UNAUTHORIZED

        spoofed = await client.post(
            "/api/v1/portal/pimart/reports",
            headers=_auth_headers(pioneer, settings),
            data={
                "title": "Spoofed image upload",
                "description": "Trying to upload an executable disguised as png image file.",
                "category": "payment",
            },
            files=[("screenshots", ("evil.png", b"MZ\x90\x00not_png", "image/png"))],
        )
        assert spoofed.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert spoofed.json()["error"]["code"] == "INVALID_ATTACHMENT"

        too_many = await client.post(
            "/api/v1/portal/pimart/reports",
            headers=_auth_headers(pioneer, settings),
            data={
                "title": "Too many screenshots",
                "description": "Uploading four screenshots when the max allowed is three.",
                "category": "payment",
            },
            files=[("screenshots", (f"s{i}.png", png_bytes, "image/png")) for i in range(4)],
        )
        assert too_many.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert too_many.json()["error"]["code"] == "TOO_MANY_ATTACHMENTS"

        # Without consent, device_browser_info must be discarded
        no_consent = await client.post(
            "/api/v1/portal/pimart/reports",
            headers=_auth_headers(pioneer, settings),
            data={
                "title": "No device consent",
                "description": "Testing that device metadata is ignored without consent.",
                "category": "auth",
                "device_info_consented": "false",
                "device_browser_info": json.dumps({"os": "should_not_persist"}),
            },
        )
        assert no_consent.status_code == status.HTTP_201_CREATED
        assert db.reports[-1].device_browser_info is None


async def test_portal_submission_rate_limit(
    portal_env: tuple[FakePortalDB, Settings, Any, list[ReportSubmittedEvent]],
) -> None:
    """Submitting >10 reports within 15 minutes returns 429 RATE_LIMITED."""
    db, settings, app, _events = portal_env
    db.add_app("pimart")
    pioneer = db.add_user("pi_rl_user", "rl_pioneer")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        for i in range(10):
            res = await client.post(
                "/api/v1/portal/pimart/reports",
                headers=_auth_headers(pioneer, settings),
                data={
                    "title": f"Issue report number {i}",
                    "description": "Detailed description of the problem encountered in app.",
                    "category": "ui_ux",
                },
            )
            assert res.status_code == status.HTTP_201_CREATED

        blocked = await client.post(
            "/api/v1/portal/pimart/reports",
            headers=_auth_headers(pioneer, settings),
            data={
                "title": "Eleventh report blocked",
                "description": "This eleventh report in 15 minutes should be rate limited.",
                "category": "ui_ux",
            },
        )
        assert blocked.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert blocked.json()["error"]["code"] == "RATE_LIMITED"
