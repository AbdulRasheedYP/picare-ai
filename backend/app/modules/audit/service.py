"""audit.service: Append-only audit log persistence."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.contracts import AuditEventInput
from app.modules.audit.models import AuditLog


async def write_audit_log(session: AsyncSession, event: AuditEventInput) -> AuditLog:
    """Add an immutable AuditLog entry to the active session without committing."""
    entry = AuditLog(
        organization_id=event.organization_id,
        application_id=event.application_id,
        actor_user_id=event.actor_user_id,
        action=event.action,
        target_type=event.target_type,
        target_id=event.target_id,
        metadata_json=dict(event.metadata),
    )
    session.add(entry)
    return entry
