"""identity.schemas: Pydantic v2 request and response schemas for Pi authentication."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PiAuthRequest(BaseModel):
    """Payload containing the Pi Browser SDK accessToken for server verification."""

    access_token: str = Field(min_length=1, max_length=4096)


class DevMockAuthRequest(BaseModel):
    """Development-only mock authentication payload (disabled outside development)."""

    pi_uid: str = Field(min_length=3, max_length=128)
    pi_username: str = Field(min_length=2, max_length=128)


class UserPublic(BaseModel):
    """Public representation of an authenticated Pioneer user."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pi_uid: str
    pi_username: str


class OrganizationSummary(BaseModel):
    """Summary of an organization membership returned by GET /auth/me."""

    organization_id: UUID
    name: str
    slug: str
    role: str
    plan: str = "free"


class AuthLoginResponse(BaseModel):
    """Response returned after successful Pi authentication."""

    user: UserPublic


class AuthMeResponse(BaseModel):
    """Response returned by GET /api/v1/auth/me."""

    user: UserPublic
    organizations: list[OrganizationSummary] = Field(default_factory=list)
