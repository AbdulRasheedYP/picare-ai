"""Unit tests for the audit logging module."""

from unittest.mock import MagicMock
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.contracts import AuditEventInput, record_audit_event
from app.modules.audit.models import AuditLog


async def test_record_audit_event_adds_audit_log_entry() -> None:
    """record_audit_event attaches a properly populated AuditLog to the session."""
    session = MagicMock(spec=AsyncSession)
    org_id = uuid4()
    app_id = uuid4()
    actor_id = uuid4()
    target_id = uuid4()

    await record_audit_event(
        session,
        AuditEventInput(
            organization_id=org_id,
            application_id=app_id,
            actor_user_id=actor_id,
            action="app.created",
            target_type="application",
            target_id=target_id,
            metadata={"reporting_slug": "pimart-checkout"},
        ),
    )

    session.add.assert_called_once()
    added_entry = session.add.call_args[0][0]
    assert isinstance(added_entry, AuditLog)
    assert added_entry.organization_id == org_id
    assert added_entry.application_id == app_id
    assert added_entry.actor_user_id == actor_id
    assert added_entry.action == "app.created"
    assert added_entry.metadata_json == {"reporting_slug": "pimart-checkout"}
