"""audit.contracts: Public DTOs and event recording interface exposed by audit."""

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True, slots=True)
class AuditEventInput:
    """Immutable payload required to append an audit log entry."""

    organization_id: UUID
    action: str
    target_type: str
    target_id: UUID
    actor_user_id: UUID | None = None
    application_id: UUID | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


async def record_audit_event(session: AsyncSession, event: AuditEventInput) -> None:
    """Persist an audit log entry within the caller's active database session."""
    from app.modules.audit.service import write_audit_log

    await write_audit_log(session, event)
