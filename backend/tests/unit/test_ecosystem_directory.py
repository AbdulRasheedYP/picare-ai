"""Unit tests for public Pi Ecosystem Directory & Bug-Hunter stats."""

import secrets
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.modules.identity.contracts import get_app_settings
from app.modules.identity.models import User
from app.modules.identity.service import create_session_token
from app.modules.incidents.models import Incident, IncidentVote
from app.modules.reporting.models import IssueReport
from app.modules.tenancy.models import Application, Organization
from app.shared.config import Settings
from app.shared.database import get_db_session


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


@pytest.mark.asyncio
async def test_public_ecosystem_directory_aggregates_only_active_apps() -> None:
    """GET /portal/directory returns active apps, resolution rates, and bug-hunter leaderboard."""
    settings = Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key=secrets.token_urlsafe(32),
    )
    now = datetime.now(UTC)
    owner = User(id=uuid4(), pi_uid="pi_dev", pi_username="dev_owner", is_active=True)
    hunter = User(id=uuid4(), pi_uid="pi_h1", pi_username="bug_hunter_99", is_active=True)

    org_pro = Organization(
        id=uuid4(), name="PiMart Labs", slug="pimart-labs", owner_user_id=owner.id, plan="pro"
    )
    org_free = Organization(
        id=uuid4(), name="Free Studio", slug="free-studio", owner_user_id=owner.id, plan="free"
    )
    app_active = Application(
        id=uuid4(),
        organization_id=org_pro.id,
        name="PiMart Checkout",
        description="Commerce portal",
        app_identifier="app_1",
        reporting_slug="pimart-checkout",
        pi_app_url="https://pimart.pinet.com",
        is_active=True,
        created_at=now,
    )
    app_inactive = Application(
        id=uuid4(),
        organization_id=org_free.id,
        name="Hidden Draft App",
        description="Draft",
        app_identifier="app_2",
        reporting_slug="hidden-draft",
        is_active=False,
        created_at=now,
    )

    inc_resolved = Incident(
        id=uuid4(),
        application_id=app_active.id,
        title="Fixed bug",
        summary="Summary",
        category="payment",
        severity="high",
        severity_overridden=False,
        status="resolved",
        report_count=1,
        estimated_affected_users=1,
        updated_at=now,
    )
    rep1 = IssueReport(
        id=uuid4(),
        application_id=app_active.id,
        incident_id=inc_resolved.id,
        reporter_user_id=hunter.id,
        tracking_ref="PIC-2026-000101",
        title="Checkout lag",
        description="Checkout lag details",
        category="payment",
        ai_status="completed",
        status="resolved",
    )

    orgs_by_id = {org_pro.id: org_pro, org_free.id: org_free}
    users_by_id = {owner.id: owner, hunter.id: hunter}

    session = AsyncMock()

    async def execute(stmt: Any) -> MagicMock:
        res = MagicMock()
        compiled = stmt.compile()
        params: dict[str, Any] = dict(compiled.params)
        entities = [d.get("entity") for d in stmt.column_descriptions]
        all_uuids = _extract_param_uuids(params)

        if Application in entities:
            res.all.return_value = [
                (app, orgs_by_id[app.organization_id].plan)
                for app in (app_active, app_inactive)
                if app.is_active
            ]
            return res
        if IssueReport in entities:
            res.scalars.return_value.all.return_value = [rep1]
            return res
        if Incident in entities:
            res.scalars.return_value.all.return_value = [inc_resolved]
            return res
        if User in entities:
            res.scalars.return_value.all.return_value = [
                u for uid, u in users_by_id.items() if uid in all_uuids
            ]
            return res
        return res

    session.execute.side_effect = execute
    app = create_app(settings)

    async def override_db() -> AsyncGenerator[Any, None]:
        yield session

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_app_settings] = lambda: settings

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/api/v1/portal/directory")
        assert resp.status_code == 200
        body = resp.json()
        assert body["summary"] == {
            "active_apps": 1,
            "total_reports": 1,
            "total_resolved_incidents": 1,
        }
        assert len(body["apps"]) == 1
        assert body["apps"][0]["name"] == "PiMart Checkout"
        assert body["apps"][0]["plan"] == "pro"
        assert body["apps"][0]["health_status"] == "operational"
        assert body["apps"][0]["resolution_rate_pct"] == 100
        assert body["top_bug_hunters"] == [
            {
                "pi_username": "bug_hunter_99",
                "total_reports": 1,
                "resolved_reports": 1,
                "points": 12,
                "rank_badge": "Silver Sentinel",
            }
        ]
        assert len(body["live_pulse"]) == 1
        assert body["live_pulse"][0]["application_name"] == "PiMart Checkout"


@pytest.mark.asyncio
async def test_app_pulse_and_me_too_vote_enforces_app_isolation() -> None:
    """GET /pulse shows public health and POST /me-too blocks cross-app incident IDs."""
    settings = Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key=secrets.token_urlsafe(32),
    )
    now = datetime.now(UTC)
    voter = User(id=uuid4(), pi_uid="pi_voter", pi_username="pioneer_voter", is_active=True)
    app_a = Application(
        id=uuid4(),
        organization_id=uuid4(),
        name="PiMart Checkout",
        description="Commerce portal",
        app_identifier="app_a",
        reporting_slug="pimart-checkout",
        is_active=True,
        settings={"allowed_categories": ["payment", "other"]},
        created_at=now,
    )
    app_b = Application(
        id=uuid4(),
        organization_id=uuid4(),
        name="Other Pi App",
        description="Other",
        app_identifier="app_b",
        reporting_slug="other-app",
        is_active=True,
        settings={"allowed_categories": ["payment", "other"]},
        created_at=now,
    )
    inc_a = Incident(
        id=uuid4(),
        application_id=app_a.id,
        title="Checkout payment hangs",
        summary="Hangs at step 3",
        category="payment",
        severity="critical",
        severity_overridden=False,
        status="under_review",
        report_count=2,
        estimated_affected_users=5,
        updated_at=now,
    )
    inc_b = Incident(
        id=uuid4(),
        application_id=app_b.id,
        title="Secret app B incident",
        summary="Only in app B",
        category="payment",
        severity="high",
        severity_overridden=False,
        status="under_review",
        report_count=1,
        estimated_affected_users=1,
        updated_at=now,
    )

    apps_by_slug = {app_a.reporting_slug: app_a, app_b.reporting_slug: app_b}
    incidents = [inc_a, inc_b]
    votes: list[IncidentVote] = []

    session = AsyncMock()
    session.add = MagicMock(
        side_effect=lambda obj: votes.append(obj) if isinstance(obj, IncidentVote) else None
    )
    session.commit = AsyncMock()
    session.refresh = AsyncMock()

    async def execute(stmt: Any) -> MagicMock:
        res = MagicMock()
        compiled = stmt.compile()
        params: dict[str, Any] = dict(compiled.params)
        entities = [d.get("entity") for d in stmt.column_descriptions]
        all_uuids = _extract_param_uuids(params)

        if User in entities:
            matched_user = voter if voter.id in all_uuids else None
            res.scalar_one_or_none.return_value = matched_user
            return res
        if Application in entities:
            slug = next(
                (v for v in params.values() if isinstance(v, str) and v in apps_by_slug),
                None,
            )
            res.scalar_one_or_none.return_value = apps_by_slug.get(slug) if slug else None
            return res
        if Incident in entities:
            matched = [
                inc
                for inc in incidents
                if (not all_uuids or inc.application_id in all_uuids)
                and (inc.id in all_uuids if len(all_uuids) >= 2 else True)
            ]
            res.scalars.return_value.all.return_value = matched
            res.scalar_one_or_none.return_value = matched[0] if matched else None
            return res
        if IncidentVote in entities or any(
            "incident_votes" in str(d) for d in stmt.column_descriptions
        ):
            matched_votes = [
                v
                for v in votes
                if v.application_id in all_uuids
                and v.user_id in all_uuids
                and (v.incident_id in all_uuids)
            ]
            res.scalars.return_value.all.return_value = [v.incident_id for v in matched_votes]
            res.scalar_one_or_none.return_value = matched_votes[0] if matched_votes else None
            return res
        return res

    session.execute.side_effect = execute
    app = create_app(settings)

    async def override_db() -> AsyncGenerator[Any, None]:
        yield session

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_app_settings] = lambda: settings

    token = create_session_token(voter.id, voter.pi_uid, settings)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        pulse_resp = await client.get("/api/v1/portal/pimart-checkout/pulse")
        assert pulse_resp.status_code == 200
        pulse_body = pulse_resp.json()
        assert pulse_body["health_status"] == "critical"
        assert pulse_body["incidents"][0]["estimated_affected_users"] == 5

        client.cookies.set(settings.session_cookie_name, token)
        vote_url = f"/api/v1/portal/pimart-checkout/incidents/{inc_a.id}/me-too"
        vote_resp = await client.post(vote_url)
        assert vote_resp.status_code == 200
        assert vote_resp.json()["estimated_affected_users"] == 6
        assert vote_resp.json()["already_voted"] is False

        dup_vote = await client.post(vote_url)
        assert dup_vote.status_code == 200
        assert dup_vote.json()["estimated_affected_users"] == 6
        assert dup_vote.json()["already_voted"] is True

        # Cross-tenant negative check: App B's incident ID cannot be voted under App A's slug
        cross_url = f"/api/v1/portal/pimart-checkout/incidents/{inc_b.id}/me-too"
        cross_resp = await client.post(cross_url)
        assert cross_resp.status_code == 404
        assert cross_resp.json()["error"]["code"] == "INCIDENT_NOT_FOUND"
