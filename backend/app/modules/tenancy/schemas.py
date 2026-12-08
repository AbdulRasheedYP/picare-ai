"""tenancy.schemas: Pydantic v2 schemas for organizations, RBAC members, and applications."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

OrgRole = Literal["owner", "admin", "developer", "viewer"]
AssignableRole = Literal["admin", "developer", "viewer"]

SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


class OrgCreateRequest(BaseModel):
    """Request payload to create a new organization."""

    name: str = Field(min_length=2, max_length=150)
    slug: str = Field(min_length=2, max_length=100, pattern=SLUG_PATTERN)


class OrgPublic(BaseModel):
    """Organization representation including the caller's role."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    role: OrgRole
    plan: str = "free"
    pro_expires_at: datetime | None = None
    created_at: datetime


class MemberInviteRequest(BaseModel):
    """Request payload to invite/add an existing Pioneer by pi_username."""

    pi_username: str = Field(min_length=2, max_length=128)
    role: AssignableRole


class MemberRoleUpdateRequest(BaseModel):
    """Request payload to update an existing organization member's role."""

    role: AssignableRole


class MemberPublic(BaseModel):
    """Organization member detail with resolved Pioneer username."""

    id: UUID
    organization_id: UUID
    user_id: UUID
    pi_username: str
    role: OrgRole
    created_at: datetime


class AppCreateRequest(BaseModel):
    """Request payload to register a Pi application under an organization."""

    name: str = Field(min_length=2, max_length=150)
    description: str = Field(default="", max_length=2000)
    pi_app_url: str | None = Field(default=None, max_length=500)
    reporting_slug: str = Field(min_length=2, max_length=100, pattern=SLUG_PATTERN)


class AppUpdateRequest(BaseModel):
    """Partial update payload for application settings and status."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    pi_app_url: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None
    settings: dict[str, Any] | None = None


class AppPublic(BaseModel):
    """Registered application representation including generated reporting URL."""

    id: UUID
    organization_id: UUID | None
    name: str
    description: str
    app_identifier: str
    reporting_slug: str
    reporting_url: str
    pi_app_url: str | None
    is_active: bool
    is_claimed: bool = True
    settings: dict[str, Any]
    created_at: datetime


class AppNominateRequest(BaseModel):
    """Pioneer submission payload to track an unclaimed Pi app in the directory."""

    name: str = Field(min_length=2, max_length=150)
    pi_app_url: str | None = Field(default=None, max_length=500)
    description: str = Field(default="", max_length=500)


class AppClaimRequest(BaseModel):
    """Developer request payload to claim an unclaimed community-tracked Pi app."""

    organization_id: UUID
