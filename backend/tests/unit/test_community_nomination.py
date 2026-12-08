"""Unit and security isolation tests for unclaimed community app nomination & claiming."""

import secrets
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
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
from app.modules.tenancy.models import Application, Organization, OrganizationMember
from app.shared.config import Settings
from app.shared.database import get_db_session


def _extract_param_uuids(params: dict[str, Any]) -> set[UUID]:
    found: set[UUID] = set()
    for value in params.values():
        if isinstance(value, UUID):
            found.add(value)
    return found


@pytest.mark.asyncio
async def test_nominate_claim_and_negative_isolation_guards() -> None:
    """Verify Pioneer nomination, unclaimed dashboard 403, role check, and org claiming."""
    settings = Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key=secrets.token_urlsafe(32),
    )
    now = datetime.now(UTC)
    pioneer = User(id=uuid4(), pi_uid="pi_nom", pi_username="pioneer_nom", is_active=True)
    dev_owner = User(id=uuid4(), pi_uid="pi_dev", pi_username="dev_owner", is_active=True)
    viewer_user = User(id=uuid4(), pi_uid="pi_view", pi_username="org_viewer", is_active=True)

    org = Organization(
        id=uuid4(),
        name="PiNet Studio",
        slug="pinet-studio",
        owner_user_id=dev_owner.id,
        plan="free",
        created_at=now,
        updated_at=now,
    )
    members = [
        OrganizationMember(
            id=uuid4(),
            organization_id=org.id,
            user_id=dev_owner.id,
            role="owner",
            created_at=now,
        ),
        OrganizationMember(
            id=uuid4(),
            organization_id=org.id,
            user_id=viewer_user.id,
            role="viewer",
            created_at=now,
        ),
    ]
    claimed_app = Application(
        id=uuid4(),
        organization_id=org.id,
        name="Already Claimed App",
        description="Owned",
        app_identifier="app_claimed1",
        reporting_slug="already-claimed",
        is_active=True,
        is_claimed=True,
        created_at=now,
        updated_at=now,
    )

    users_by_id = {u.id: u for u in (pioneer, dev_owner, viewer_user)}
    apps: list[Application] = [claimed_app]
    audits: list[AuditLog] = []

    def _add(obj: Any) -> None:
        if isinstance(obj, Application):
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()
            if getattr(obj, "created_at", None) is None:
                obj.created_at = now
            if getattr(obj, "updated_at", None) is None:
                obj.updated_at = now
            apps.append(obj)
        elif isinstance(obj, AuditLog):
            audits.append(obj)

    session = AsyncMock()
    session.add = MagicMock(side_effect=_add)
    session.commit = AsyncMock()
    session.refresh = AsyncMock()

    async def execute(stmt: Any) -> MagicMock:
        res = MagicMock()
        compiled = stmt.compile()
        params: dict[str, Any] = dict(compiled.params)
        entities = [d.get("entity") for d in stmt.column_descriptions]
        all_uuids = _extract_param_uuids(params)

        if User in entities:
            uid = next((u for u in all_uuids if u in users_by_id), None)
            res.scalar_one_or_none.return_value = users_by_id.get(uid) if uid else None
            return res
        if Organization in entities:
            oid = next((u for u in all_uuids if u == org.id), None)
            res.scalar_one_or_none.return_value = org if oid else None
            return res
        if OrganizationMember in entities:
            matched_member = next(
                (m for m in members if m.organization_id in all_uuids and m.user_id in all_uuids),
                None,
            )
            res.scalar_one_or_none.return_value = matched_member
            return res
        if Application in entities or any(d.get("name") == "id" for d in stmt.column_descriptions):
            slugs = {v for v in params.values() if isinstance(v, str)}
            matched_app = next(
                (a for a in apps if a.id in all_uuids or a.reporting_slug in slugs),
                None,
            )
            res.scalar_one_or_none.return_value = matched_app
            return res
        return res

    session.execute.side_effect = execute
    app = create_app(settings)

    async def override_db() -> AsyncGenerator[Any, None]:
        yield session

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_app_settings] = lambda: settings

    pioneer_token = create_session_token(pioneer.id, pioneer.pi_uid, settings)
    owner_token = create_session_token(dev_owner.id, dev_owner.pi_uid, settings)
    viewer_token = create_session_token(viewer_user.id, viewer_user.pi_uid, settings)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Unauthenticated nominate blocked
        unauth = await client.post("/api/v1/portal/nominate", json={"name": "PiNet Explorer"})
        assert unauth.status_code == 401

        # 2. Pioneer nominates an unclaimed Pi app cleanly
        client.cookies.set(settings.session_cookie_name, pioneer_token)
        nom_resp = await client.post(
            "/api/v1/portal/nominate",
            json={
                "name": "PiNet Explorer",
                "pi_app_url": "https://explorer.pinet.com",
                "description": "PiNet decentralized directory gateway",
            },
        )
        assert nom_resp.status_code == 201
        nom_body = nom_resp.json()
        assert nom_body["is_claimed"] is False
        assert nom_body["organization_id"] is None
        assert nom_body["reporting_slug"] == "pinet-explorer"
        unclaimed_id = nom_body["id"]

        # 3. Accessing dashboard on an unclaimed app returns 403 FORBIDDEN_APP_ACCESS
        client.cookies.set(settings.session_cookie_name, owner_token)
        dash_denied = await client.get(f"/api/v1/apps/{unclaimed_id}/dashboard")
        assert dash_denied.status_code == 403

        # 4. Organization viewer cannot claim an unclaimed app (403 FORBIDDEN_ORG_ACCESS)
        client.cookies.set(settings.session_cookie_name, viewer_token)
        viewer_claim = await client.post(
            f"/api/v1/apps/{unclaimed_id}/claim",
            json={"organization_id": str(org.id)},
        )
        assert viewer_claim.status_code == 403

        # 5. Claiming an already-claimed app returns 409 APP_ALREADY_CLAIMED
        client.cookies.set(settings.session_cookie_name, owner_token)
        reclaim = await client.post(
            f"/api/v1/apps/{claimed_app.id}/claim",
            json={"organization_id": str(org.id)},
        )
        assert reclaim.status_code == 409
        assert reclaim.json()["error"]["code"] == "APP_ALREADY_CLAIMED"

        # 6. Org owner claims the unclaimed app -> 200 + audit log
        claim_resp = await client.post(
            f"/api/v1/apps/{unclaimed_id}/claim",
            json={"organization_id": str(org.id)},
        )
        assert claim_resp.status_code == 200
        claimed_json = claim_resp.json()
        assert claimed_json["is_claimed"] is True
        assert claimed_json["organization_id"] == str(org.id)
        assert len(audits) == 1
        assert audits[0].action == "application.claimed"
