"""identity.pi_client: Server-side verification client for Pi Platform /v2/me."""

from typing import Protocol

import httpx
from fastapi import status
from pydantic import BaseModel, Field

from app.shared.errors import AppError


class PiUserPayload(BaseModel):
    """Verified identity fields returned by Pi Platform /v2/me."""

    uid: str = Field(min_length=1, max_length=128)
    username: str = Field(min_length=1, max_length=128)


class PiPlatformVerifier(Protocol):
    """Protocol enabling clean dependency injection and mocking of Pi verification."""

    async def verify_access_token(self, access_token: str) -> PiUserPayload:
        """Verify a Pi access token and return the verified Pi user payload."""
        ...


class HttpPiPlatformVerifier:
    """Official Pi Platform REST API verifier using GET /v2/me."""

    def __init__(self, base_url: str, timeout_seconds: float = 5.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    async def verify_access_token(self, access_token: str) -> PiUserPayload:
        """Verify access_token against Pi Platform /v2/me over HTTPS."""
        token = access_token.strip()
        if not token:
            raise AppError(
                code="INVALID_PI_TOKEN",
                message="Pi access token is missing or invalid.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        url = f"{self._base_url}/v2/me"
        headers = {"Authorization": f"Bearer {token}"}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            raise AppError(
                code="PI_PLATFORM_UNAVAILABLE",
                message="Unable to reach Pi Platform for token verification.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN):
            raise AppError(
                code="INVALID_PI_TOKEN",
                message="Pi access token is invalid or expired.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if response.status_code != status.HTTP_200_OK:
            raise AppError(
                code="PI_PLATFORM_UNAVAILABLE",
                message="Pi Platform returned an unexpected verification error.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )

        try:
            payload = PiUserPayload.model_validate(response.json())
        except Exception as exc:
            raise AppError(
                code="PI_PLATFORM_UNAVAILABLE",
                message="Pi Platform returned malformed identity data.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        return payload
