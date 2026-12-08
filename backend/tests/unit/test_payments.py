"""Unit and API tests for Pi Payments verification, Pro upgrades, and security."""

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
from app.modules.payments.models import PiPayment
from app.modules.payments.pi_client import HttpPiPaymentClient, PiPaymentPlatformResult
from app.modules.payments.router import get_pi_payment_client
from app.modules.tenancy.models import Application, Organization, OrganizationMember
from app.shared.config import Settings
from app.shared.database import get_db_session
from app.shared.errors import AppError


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


class FakePaymentsDB:
    """In-memory AsyncSession simulator supporting users, orgs, members, apps, payments."""

    def __init__(self) -> None:
        self.users: dict[UUID, User] = {}
        self.orgs: dict[UUID, Organization] = {}
        self.members: dict[UUID, OrganizationMember] = {}
        self.apps: dict[UUID, Application] = {}
        self.payments: dict[UUID, PiPayment] = {}
        self.audit_logs: list[AuditLog] = []

    def build_session(self) -> AsyncMock:
        """Create AsyncMock wired to in-memory collections."""
        session = AsyncMock()
        now = datetime.now(UTC)

        def add_obj(obj: Any) -> None:
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()
            if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
                obj.created_at = now
            if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
                obj.updated_at = now
            if isinstance(obj, PiPayment):
                self.payments[obj.id] = obj
            elif isinstance(obj, AuditLog):
                self.audit_logs.append(obj)

        session.add = MagicMock(side_effect=add_obj)
        session.flush = AsyncMock()
        session.commit = AsyncMock()
        session.refresh = AsyncMock()

        async def execute(stmt: Any) -> MagicMock:
            res = MagicMock()
            compiled = stmt.compile()
            params: dict[str, Any] = dict(compiled.params)
            entities = [d.get("entity") for d in stmt.column_descriptions]
            all_uuids = _extract_param_uuids(params)

            if User in entities:
                matched = next((u for u in self.users.values() if u.id in all_uuids), None)
                res.scalar_one_or_none.return_value = matched
                return res

            if Organization in entities:
                matched_org = next((o for o in self.orgs.values() if o.id in all_uuids), None)
                res.scalar_one_or_none.return_value = matched_org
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

            if Application in entities:
                matched_app = next((a for a in self.apps.values() if a.id in all_uuids), None)
                res.scalar_one_or_none.return_value = matched_app
                return res

            if PiPayment in entities:
                pid_val = next(
                    (v for k, v in params.items() if k.startswith("pi_payment_id_")), None
                )
                if pid_val is not None:
                    matched_pay = next(
                        (p for p in self.payments.values() if p.pi_payment_id == pid_val), None
                    )
                    res.scalar_one_or_none.return_value = matched_pay
                    return res
                rows = [p for p in self.payments.values() if p.payer_user_id in all_uuids]
                rows.sort(key=lambda item: item.created_at, reverse=True)
                res.scalars.return_value.all.return_value = rows
                return res

            return res

        session.execute.side_effect = execute
        return session


class FakePaymentClient:
    """Deterministic Pi Platform payment client tracking approve/complete calls."""

    def __init__(self) -> None:
        self.approved: list[str] = []
        self.completed: list[tuple[str, str]] = []

    async def approve_payment(self, payment_id: str) -> PiPaymentPlatformResult:
        self.approved.append(payment_id)
        return PiPaymentPlatformResult(identifier=payment_id, amount=5.0)

    async def complete_payment(self, payment_id: str, txid: str) -> PiPaymentPlatformResult:
        self.completed.append((payment_id, txid))
        return PiPaymentPlatformResult(identifier=payment_id, amount=5.0)


def _seed_payments_context() -> dict[str, Any]:
    db = FakePaymentsDB()
    owner = User(id=uuid4(), pi_uid="pi_owner", pi_username="alice_owner", is_active=True)
    viewer = User(id=uuid4(), pi_uid="pi_viewer", pi_username="bob_viewer", is_active=True)
    outsider = User(id=uuid4(), pi_uid="pi_outsider", pi_username="eve_other", is_active=True)
    for u in (owner, viewer, outsider):
        db.users[u.id] = u

    org = Organization(
        id=uuid4(), name="PiPay Labs", slug="pipay-labs", owner_user_id=owner.id, plan="free"
    )
    db.orgs[org.id] = org

    m_owner = OrganizationMember(id=uuid4(), organization_id=org.id, user_id=owner.id, role="owner")
    m_viewer = OrganizationMember(
        id=uuid4(), organization_id=org.id, user_id=viewer.id, role="viewer"
    )
    db.members[m_owner.id] = m_owner
    db.members[m_viewer.id] = m_viewer

    return {"db": db, "owner": owner, "viewer": viewer, "outsider": outsider, "org": org}


@pytest.mark.asyncio
async def test_pi_payment_approve_complete_upgrades_org_pro_and_is_idempotent() -> None:
    """Server approves & completes Pi payment, activating org Pro plan and audit logs."""
    seed = _seed_payments_context()
    settings = Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key=secrets.token_urlsafe(32),
    )
    fake_client = FakePaymentClient()
    app = create_app(settings)
    session = seed["db"].build_session()

    async def override_db() -> AsyncGenerator[Any, None]:
        yield session

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_app_settings] = lambda: settings
    app.dependency_overrides[get_pi_payment_client] = lambda: fake_client

    owner_token = create_session_token(seed["owner"].id, seed["owner"].pi_uid, settings)
    hdr = {"Authorization": f"Bearer {owner_token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        plans_res = await client.get("/api/v1/payments/plans")
        assert plans_res.status_code == 200
        assert len(plans_res.json()["plans"]) == 2

        approve_res = await client.post(
            "/api/v1/payments/approve",
            json={
                "payment_id": "pi_pay_12345",
                "payment_type": "org_pro_upgrade",
                "organization_id": str(seed["org"].id),
                "amount_pi": 5.0,
                "memo": "PiCare Pro Workspace (30 days)",
            },
            headers=hdr,
        )
        assert approve_res.status_code == 200
        assert approve_res.json()["status"] == "approved"
        assert fake_client.approved == ["pi_pay_12345"]

        complete_res = await client.post(
            "/api/v1/payments/complete",
            json={"payment_id": "pi_pay_12345", "txid": "tx_hash_abcdef"},
            headers=hdr,
        )
        assert complete_res.status_code == 200
        assert complete_res.json()["status"] == "completed"
        assert complete_res.json()["txid"] == "tx_hash_abcdef"
        assert seed["org"].plan == "pro"
        assert seed["org"].pro_expires_at is not None

        # Idempotent retry does not double-call Pi /complete
        retry_res = await client.post(
            "/api/v1/payments/complete",
            json={"payment_id": "pi_pay_12345", "txid": "tx_hash_abcdef"},
            headers=hdr,
        )
        assert retry_res.status_code == 200
        assert len(fake_client.completed) == 1

        history_res = await client.get("/api/v1/payments/history", headers=hdr)
        assert history_res.status_code == 200
        assert len(history_res.json()) == 1

    actions = [log.action for log in seed["db"].audit_logs]
    assert "payment.approved" in actions
    assert "payment.completed" in actions


@pytest.mark.asyncio
async def test_payment_validation_and_cross_user_403_isolation() -> None:
    """Underpaid amounts fail 422; viewers and outsiders receive 403 across payment routes."""
    seed = _seed_payments_context()
    settings = Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key=secrets.token_urlsafe(32),
    )
    fake_client = FakePaymentClient()
    app = create_app(settings)
    session = seed["db"].build_session()

    async def override_db() -> AsyncGenerator[Any, None]:
        yield session

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_app_settings] = lambda: settings
    app.dependency_overrides[get_pi_payment_client] = lambda: fake_client

    owner_hdr = {
        "Authorization": f"Bearer {create_session_token(seed['owner'].id, 'pi_owner', settings)}"
    }
    viewer_hdr = {
        "Authorization": f"Bearer {create_session_token(seed['viewer'].id, 'pi_viewer', settings)}"
    }
    outsider_tok = create_session_token(seed["outsider"].id, "pi_outsider", settings)
    outsider_hdr = {"Authorization": f"Bearer {outsider_tok}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        low_res = await client.post(
            "/api/v1/payments/approve",
            json={
                "payment_id": "pi_pay_underpaid",
                "payment_type": "org_pro_upgrade",
                "organization_id": str(seed["org"].id),
                "amount_pi": 1.0,
                "memo": "Underpaid",
            },
            headers=owner_hdr,
        )
        assert low_res.status_code == 422

        for blocked_hdr in (viewer_hdr, outsider_hdr):
            res = await client.post(
                "/api/v1/payments/approve",
                json={
                    "payment_id": "pi_pay_forbidden",
                    "payment_type": "org_pro_upgrade",
                    "organization_id": str(seed["org"].id),
                    "amount_pi": 5.0,
                    "memo": "Unauthorized attempt",
                },
                headers=blocked_hdr,
            )
            assert res.status_code == 403

        await client.post(
            "/api/v1/payments/approve",
            json={
                "payment_id": "pi_pay_owned",
                "payment_type": "org_pro_upgrade",
                "organization_id": str(seed["org"].id),
                "amount_pi": 5.0,
                "memo": "Owner pay",
            },
            headers=owner_hdr,
        )
        hijack_res = await client.post(
            "/api/v1/payments/complete",
            json={"payment_id": "pi_pay_owned", "txid": "tx_hijack"},
            headers=outsider_hdr,
        )
        assert hijack_res.status_code == 403


@pytest.mark.asyncio
async def test_dev_simulate_route_absent_in_prod_and_requires_api_key_in_http_client() -> None:
    """Dev payment simulator route is hidden in production; HttpPiPaymentClient requires key."""
    seed = _seed_payments_context()
    prod_settings = Settings(
        env="production",
        enable_dev_mock_auth=False,
        session_secret_key=secrets.token_urlsafe(32),
    )
    prod_app = create_app(prod_settings)
    prod_token = create_session_token(seed["owner"].id, "pi_owner", prod_settings)

    async with AsyncClient(transport=ASGITransport(app=prod_app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/payments/dev-simulate",
            json={"organization_id": str(seed["org"].id)},
            headers={"Authorization": f"Bearer {prod_token}"},
        )
        assert res.status_code == 404

    dev_settings = Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key=secrets.token_urlsafe(32),
    )
    dev_app = create_app(dev_settings)
    session = seed["db"].build_session()

    async def override_db() -> AsyncGenerator[Any, None]:
        yield session

    dev_app.dependency_overrides[get_db_session] = override_db
    dev_app.dependency_overrides[get_app_settings] = lambda: dev_settings
    dev_token = create_session_token(seed["owner"].id, "pi_owner", dev_settings)

    async with AsyncClient(transport=ASGITransport(app=dev_app), base_url="http://test") as client:
        sim_res = await client.post(
            "/api/v1/payments/dev-simulate",
            json={"organization_id": str(seed["org"].id)},
            headers={"Authorization": f"Bearer {dev_token}"},
        )
        assert sim_res.status_code == 200
        assert sim_res.json()["status"] == "completed"
        assert seed["org"].plan == "pro"

    http_client = HttpPiPaymentClient(base_url="https://api.minepi.com", api_key="")
    with pytest.raises(AppError) as exc_info:
        await http_client.approve_payment("pi_test_id")
    assert exc_info.value.code == "PI_API_KEY_NOT_CONFIGURED"
