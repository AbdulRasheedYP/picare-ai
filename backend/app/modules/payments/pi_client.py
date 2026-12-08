"""payments.pi_client: Server-side client for Pi Platform /v2/payments APIs."""

from typing import Any, Protocol

import httpx
from fastapi import status
from pydantic import BaseModel

from app.shared.errors import AppError


class PiPaymentPlatformResult(BaseModel):
    """Subset of Pi Platform /v2/payments/{payment_id} JSON response."""

    identifier: str
    amount: float | None = None
    memo: str | None = None
    status: dict[str, Any] | None = None


class PiPaymentPlatformClient(Protocol):
    """Protocol abstracting Pi Platform payment approval and completion APIs."""

    async def approve_payment(self, payment_id: str) -> PiPaymentPlatformResult:
        """Approve a user-to-app Pi payment on Pi Platform servers."""
        ...

    async def complete_payment(self, payment_id: str, txid: str) -> PiPaymentPlatformResult:
        """Complete a blockchain-submitted Pi payment with its txid."""
        ...


class HttpPiPaymentClient:
    """Official Pi Platform HTTP client for /v2/payments/{id}/approve & /complete."""

    def __init__(self, base_url: str, api_key: str, timeout_seconds: float = 10.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key.strip()
        self._timeout = timeout_seconds

    def _headers(self) -> dict[str, str]:
        if not self._api_key:
            raise AppError(
                code="PI_API_KEY_NOT_CONFIGURED",
                message="PI_API_KEY is required on the server to verify Pi payments.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return {"Authorization": f"Key {self._api_key}"}

    async def approve_payment(self, payment_id: str) -> PiPaymentPlatformResult:
        """POST /v2/payments/{payment_id}/approve with Pi Server API key."""
        url = f"{self._base_url}/v2/payments/{payment_id}/approve"
        return await self._post(url, json_body=None)

    async def complete_payment(self, payment_id: str, txid: str) -> PiPaymentPlatformResult:
        """POST /v2/payments/{payment_id}/complete with confirmed blockchain txid."""
        url = f"{self._base_url}/v2/payments/{payment_id}/complete"
        return await self._post(url, json_body={"txid": txid})

    async def _post(
        self,
        url: str,
        json_body: dict[str, Any] | None,
    ) -> PiPaymentPlatformResult:
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(url, headers=self._headers(), json=json_body)
        except httpx.RequestError as exc:
            raise AppError(
                code="PI_PLATFORM_UNAVAILABLE",
                message="Unable to reach Pi Platform payment service.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN):
            raise AppError(
                code="PI_PAYMENT_AUTH_FAILED",
                message="Pi Platform rejected the server payment API key.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )
        if response.status_code == status.HTTP_404_NOT_FOUND:
            raise AppError(
                code="PI_PAYMENT_NOT_FOUND",
                message="Payment identifier was not found on Pi Platform.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if response.status_code >= 400:
            raise AppError(
                code="PI_PAYMENT_REJECTED",
                message=f"Pi Platform payment call failed with HTTP {response.status_code}.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )

        return PiPaymentPlatformResult.model_validate(response.json())
