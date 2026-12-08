"""Tests for tenancy CRUD, RBAC permissions, audit logging, and cross-tenant isolation."""

import secrets
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import Depends, status
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import create_app
from app.modules.audit.models import AuditLog
from app.modules.identity.models import User
from app.modules.identity.service import create_session_token
from app.modules.tenancy.contracts import AppContextDTO, require_app_role
from app.modules.tenancy.models import Application, Organization, OrganizationMember
from app.shared.config import Settings
from app.shared.database import get_db_session


class InMemoryTenancyDB:
    """In-memory store simulating SQLAlchemy AsyncSession for identity, tenancy, and audit."""

    def __init__(self) -> None:
        self.users: dict[UUID, User] = {}
        self.orgs: dict[UUID, Organization] = {}
        self.members: dict[UUID, OrganizationMember] = {}
        self.apps: dict[UUID, Application] = {}
        self.audits: list[AuditLog] = []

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
            if isinstance(obj, User):
                self.users[obj.id] = obj
            elif isinstance(obj, Organization):
                self.orgs[obj.id] = obj
            elif isinstance(obj, OrganizationMember):
                self.members[obj.id] = obj
            elif isinstance(obj, Application):
                self.apps[obj.id] = obj
            elif isinstance(obj, AuditLog):
                self.audits.append(obj)

        async def _execute(stmt: Any) -> MagicMock:
            result = MagicMock()
            entities = [d.get("entity") for d in stmt.column_descriptions]
            compiled = stmt.compile()
            params = compiled.params
            sql_text = str(compiled)

            rows = self._query(entities, params, sql_text)
            first_val = rows[0] if rows else None

            result.scalar_one_or_none.return_value = first_val
            result.scalar_one.return_value = first_val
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

        # Join query: (Organization, OrganizationMember.role)
        if Organization in entities and len(entities) == 2:
            user_id = param_vals[0]
            return [
                (self.orgs[m.organization_id], m.role)
                for m in self.members.values()
                if m.user_id == user_id and m.organization_id in self.orgs
            ]

        if entities == [User]:
            if "lower(users.pi_username)" in sql_text:
                target_name = str(param_vals[0]).lower()
                return [
                    u
                    for u in self.users.values()
                    if u.pi_username.lower() == target_name and u.is_active
                ]
            if "IN" in sql_text:
                ids = {v for v in param_vals if isinstance(v, UUID)}
                return [u for u in self.users.values() if u.id in ids]
            for v in param_vals:
                if v in self.users:
                    return [self.users[v]]
            return []

        if entities == [Organization]:
            for v in param_vals:
                if v in self.orgs:
                    return [self.orgs[v]]
                if isinstance(v, str):
                    return [o for o in self.orgs.values() if o.slug == v]
            return []

        if entities == [OrganizationMember]:
            if "organization_members.id =" in sql_text:
                mem_id, org_id = param_vals[0], param_vals[1]
                return [
                    m
                    for m in self.members.values()
                    if m.id == mem_id and m.organization_id == org_id
                ]
            if "organization_members.user_id =" in sql_text:
                org_id, uid = param_vals[0], param_vals[1]
                return [
                    m
                    for m in self.members.values()
                    if m.organization_id == org_id and m.user_id == uid
                ]
            org_id = param_vals[0]
            return [m for m in self.members.values() if m.organization_id == org_id]

        if entities == [Application]:
            if "applications.reporting_slug =" in sql_text:
                slug = param_vals[0]
                return [a for a in self.apps.values() if a.reporting_slug == slug]
            if "applications.organization_id =" in sql_text:
                org_id = param_vals[0]
                return [a for a in self.apps.values() if a.organization_id == org_id]
            for v in param_vals:
                if v in self.apps:
                    return [self.apps[v]]
            return []

        return []


@pytest.fixture
def tenancy_setup() -> tuple[InMemoryTenancyDB, Settings, Any]:
    db = InMemoryTenancyDB()
    settings = Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key=secrets.token_urlsafe(32),
        public_portal_base_url="https://picare.example.com",
    )
    app = create_app(settings)
    session = db.build_session()

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_db_session] = override_db

    @app.get("/api/v1/_test-app-guard/{app_id}")
    async def guarded_route(
        ctx: AppContextDTO = Depends(require_app_role("owner", "admin", "developer")),
    ) -> dict[str, str]:
        return {"app_id": str(ctx.id), "role": ctx.caller_role}

    return db, settings, app


def _auth_headers(user: User, settings: Settings) -> dict[str, str]:
    token = create_session_token(user.id, user.pi_uid, settings)
    return {"Authorization": f"Bearer {token}"}


async def test_org_app_onboarding_and_auth_me_flow(
    tenancy_setup: tuple[InMemoryTenancyDB, Settings, Any],
) -> None:
    """Owner can create org, register app, get reporting URL, and see org in /auth/me."""
    db, settings, app = tenancy_setup
    owner = db.add_user("pi_owner_1", "owner_one")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        org_res = await client.post(
            "/api/v1/orgs",
            json={"name": "PiPay Labs", "slug": "pipay-labs"},
            headers=_auth_headers(owner, settings),
        )
        assert org_res.status_code == status.HTTP_201_CREATED
        org_id = org_res.json()["id"]
        assert org_res.json()["role"] == "owner"

        dup_org = await client.post(
            "/api/v1/orgs",
            json={"name": "PiPay Dup", "slug": "pipay-labs"},
            headers=_auth_headers(owner, settings),
        )
        assert dup_org.status_code == status.HTTP_409_CONFLICT
        assert dup_org.json()["error"]["code"] == "ORG_SLUG_TAKEN"

        app_res = await client.post(
            f"/api/v1/orgs/{org_id}/apps",
            json={
                "name": "PiMart Checkout",
                "description": "Storefront app",
                "reporting_slug": "pimart-checkout",
            },
            headers=_auth_headers(owner, settings),
        )
        assert app_res.status_code == status.HTTP_201_CREATED
        app_data = app_res.json()
        assert app_data["app_identifier"].startswith("app_")
        assert app_data["reporting_url"] == "https://picare.example.com/report/pimart-checkout"

        me_res = await client.get("/api/v1/auth/me", headers=_auth_headers(owner, settings))
        assert me_res.status_code == status.HTTP_200_OK
        assert len(me_res.json()["organizations"]) == 1
        assert me_res.json()["organizations"][0]["slug"] == "pipay-labs"
        assert me_res.json()["organizations"][0]["role"] == "owner"

    actions = [entry.action for entry in db.audits]
    assert "org.created" in actions
    assert "app.created" in actions


async def test_member_invite_rbac_and_role_restrictions(
    tenancy_setup: tuple[InMemoryTenancyDB, Settings, Any],
) -> None:
    """Owner/admin invites work; developers cannot invite; only owner can assign admin."""
    db, settings, app = tenancy_setup
    owner = db.add_user("pi_own", "org_owner")
    dev = db.add_user("pi_dev", "dev_sara")
    admin_candidate = db.add_user("pi_adm", "admin_ali")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        org_id = (
            await client.post(
                "/api/v1/orgs",
                json={"name": "Alpha", "slug": "alpha"},
                headers=_auth_headers(owner, settings),
            )
        ).json()["id"]

        # Unregistered Pioneer cannot be invited
        missing_res = await client.post(
            f"/api/v1/orgs/{org_id}/members",
            json={"pi_username": "never_logged_in", "role": "developer"},
            headers=_auth_headers(owner, settings),
        )
        assert missing_res.status_code == status.HTTP_404_NOT_FOUND

        # Owner invites developer
        inv_res = await client.post(
            f"/api/v1/orgs/{org_id}/members",
            json={"pi_username": "DEV_SARA", "role": "developer"},
            headers=_auth_headers(owner, settings),
        )
        assert inv_res.status_code == status.HTTP_201_CREATED
        assert inv_res.json()["pi_username"] == "dev_sara"

        # Duplicate invite blocked
        dup_inv = await client.post(
            f"/api/v1/orgs/{org_id}/members",
            json={"pi_username": "dev_sara", "role": "developer"},
            headers=_auth_headers(owner, settings),
        )
        assert dup_inv.status_code == status.HTTP_409_CONFLICT

        # Developer cannot invite other members
        dev_inv = await client.post(
            f"/api/v1/orgs/{org_id}/members",
            json={"pi_username": "admin_ali", "role": "viewer"},
            headers=_auth_headers(dev, settings),
        )
        assert dev_inv.status_code == status.HTTP_403_FORBIDDEN

        # Owner invites admin_ali as admin, then verifies admin cannot promote to admin
        adm_res = await client.post(
            f"/api/v1/orgs/{org_id}/members",
            json={"pi_username": "admin_ali", "role": "admin"},
            headers=_auth_headers(owner, settings),
        )
        assert adm_res.status_code == status.HTTP_201_CREATED

        dev_member_id = inv_res.json()["id"]
        adm_promote_attempt = await client.patch(
            f"/api/v1/orgs/{org_id}/members/{dev_member_id}",
            json={"role": "admin"},
            headers=_auth_headers(admin_candidate, settings),
        )
        assert adm_promote_attempt.status_code == status.HTTP_403_FORBIDDEN
        assert adm_promote_attempt.json()["error"]["code"] == "FORBIDDEN_ROLE_ASSIGNMENT"


async def test_cross_tenant_isolation_returns_403(
    tenancy_setup: tuple[InMemoryTenancyDB, Settings, Any],
) -> None:
    """User A (Owner of Org 1 / App 1) must get 403 accessing Org 2 / App 2."""
    db, settings, app = tenancy_setup
    user_a = db.add_user("pi_user_a", "user_a")
    user_b = db.add_user("pi_user_b", "user_b")
    viewer_b = db.add_user("pi_viewer_b", "viewer_b")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        org1_id = (
            await client.post(
                "/api/v1/orgs",
                json={"name": "Org One", "slug": "org-one"},
                headers=_auth_headers(user_a, settings),
            )
        ).json()["id"]
        await client.post(
            f"/api/v1/orgs/{org1_id}/apps",
            json={"name": "App One", "reporting_slug": "app-one"},
            headers=_auth_headers(user_a, settings),
        )

        org2_id = (
            await client.post(
                "/api/v1/orgs",
                json={"name": "Org Two", "slug": "org-two"},
                headers=_auth_headers(user_b, settings),
            )
        ).json()["id"]
        app2_id = (
            await client.post(
                f"/api/v1/orgs/{org2_id}/apps",
                json={"name": "App Two", "reporting_slug": "app-two"},
                headers=_auth_headers(user_b, settings),
            )
        ).json()["id"]

        await client.post(
            f"/api/v1/orgs/{org2_id}/members",
            json={"pi_username": "viewer_b", "role": "viewer"},
            headers=_auth_headers(user_b, settings),
        )

        # User A attempts cross-tenant org & app access
        assert (
            await client.get(
                f"/api/v1/orgs/{org2_id}/apps",
                headers=_auth_headers(user_a, settings),
            )
        ).status_code == status.HTTP_403_FORBIDDEN

        assert (
            await client.get(
                f"/api/v1/apps/{app2_id}",
                headers=_auth_headers(user_a, settings),
            )
        ).status_code == status.HTTP_403_FORBIDDEN

        assert (
            await client.patch(
                f"/api/v1/apps/{app2_id}",
                json={"name": "Hacked"},
                headers=_auth_headers(user_a, settings),
            )
        ).status_code == status.HTTP_403_FORBIDDEN

        assert (
            await client.get(
                f"/api/v1/_test-app-guard/{app2_id}",
                headers=_auth_headers(user_a, settings),
            )
        ).status_code == status.HTTP_403_FORBIDDEN

        # Viewer in Org 2 can read app2, but cannot patch app2 or pass developer guard
        assert (
            await client.get(
                f"/api/v1/apps/{app2_id}",
                headers=_auth_headers(viewer_b, settings),
            )
        ).status_code == status.HTTP_200_OK

        assert (
            await client.patch(
                f"/api/v1/apps/{app2_id}",
                json={"is_active": False},
                headers=_auth_headers(viewer_b, settings),
            )
        ).status_code == status.HTTP_403_FORBIDDEN

        assert (
            await client.get(
                f"/api/v1/_test-app-guard/{app2_id}",
                headers=_auth_headers(viewer_b, settings),
            )
        ).status_code == status.HTTP_403_FORBIDDEN
