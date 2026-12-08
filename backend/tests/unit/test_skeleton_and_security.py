"""Unit tests for skeleton health endpoint, config security invariants, and shared tools."""

from pathlib import Path

import pytest
from fastapi import status
from httpx import AsyncClient
from pydantic import ValidationError

from app.main import create_app
from app.shared.config import Settings
from app.shared.errors import AppError
from app.shared.rate_limit import InMemoryRateLimiter
from app.shared.storage import LocalStorageService


def test_dev_mock_auth_forbidden_outside_development() -> None:
    """ENABLE_DEV_MOCK_AUTH=true must fail fast in staging or production."""
    with pytest.raises(ValidationError, match="ENABLE_DEV_MOCK_AUTH"):
        Settings(
            env="production",
            enable_dev_mock_auth=True,
            session_secret_key="prod-secret-key-with-at-least-32-characters",
        )


def test_short_session_secret_forbidden_in_production() -> None:
    """Production must require at least 32 chars for SESSION_SECRET_KEY."""
    with pytest.raises(ValidationError, match="SESSION_SECRET_KEY"):
        Settings(
            env="production",
            enable_dev_mock_auth=False,
            session_secret_key="short",
        )


async def test_health_endpoint_returns_request_id(async_client: AsyncClient) -> None:
    """Health endpoint returns 200 and attaches X-Request-ID header."""
    response = await async_client.get("/api/v1/health")
    assert response.status_code == status.HTTP_200_OK
    assert response.headers.get("X-Request-ID", "").startswith("req_")
    data = response.json()
    assert set(data.keys()) == {"status", "database", "pgvector"}


async def test_error_envelope_matches_contract(test_settings: Settings) -> None:
    """AppError is serialized into the standard error envelope with request_id."""
    from httpx import ASGITransport

    app = create_app(test_settings)

    @app.get("/api/v1/_test-error")
    async def raise_test_error() -> None:
        raise AppError(
            code="FORBIDDEN_APP_ACCESS",
            message="Denied",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get(
            "/api/v1/_test-error",
            headers={"X-Request-ID": "req_custom_123"},
        )

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json() == {
        "error": {
            "code": "FORBIDDEN_APP_ACCESS",
            "message": "Denied",
            "details": None,
            "request_id": "req_custom_123",
        }
    }


async def test_local_storage_blocks_path_traversal(tmp_path: Path) -> None:
    """LocalStorageService must reject keys attempting directory traversal."""
    storage = LocalStorageService(str(tmp_path))
    with pytest.raises(ValueError, match="outside configured root"):
        await storage.save_bytes("../../etc/passwd", b"bad")

    saved_key = await storage.save_bytes("apps/app1/test.png", b"pngbytes")
    assert saved_key == "apps/app1/test.png"
    assert await storage.read_bytes(saved_key) == b"pngbytes"
    await storage.delete(saved_key)


def test_rate_limiter_enforces_limit() -> None:
    """InMemoryRateLimiter raises AppError(429) once limit is exceeded."""
    limiter = InMemoryRateLimiter()
    limiter.check("ip:1.2.3.4", max_requests=2, window_seconds=60)
    limiter.check("ip:1.2.3.4", max_requests=2, window_seconds=60)
    with pytest.raises(AppError) as exc_info:
        limiter.check("ip:1.2.3.4", max_requests=2, window_seconds=60)
    assert exc_info.value.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert exc_info.value.code == "RATE_LIMITED"
