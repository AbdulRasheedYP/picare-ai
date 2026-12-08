"""audit.schemas: Pydantic v2 response schemas for audit log inspection."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AuditLogPublic(BaseModel):
    """Serialized audit log record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    application_id: UUID | None
    actor_user_id: UUID | None
    action: str
    target_type: str
    target_id: UUID
    metadata_json: dict[str, Any]
    created_at: datetime
