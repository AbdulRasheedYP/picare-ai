"""Shared pytest fixtures for PiCare AI backend tests."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import create_app
from app.shared.config import Settings
from app.shared.database import get_db_session


@pytest.fixture
def test_settings() -> Settings:
    """Return safe development settings for unit tests."""
    return Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key="test-secret-key-with-at-least-32-characters",
    )


@pytest.fixture
async def async_client(test_settings: Settings) -> AsyncIterator[AsyncClient]:
    """Return an AsyncClient bound to the FastAPI app with mocked DB session."""
    app = create_app(test_settings)
    mock_result = MagicMock()
    mock_result.scalar.return_value = True
    mock_session = AsyncMock(spec=AsyncSession)
    mock_session.execute.return_value = mock_result

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield mock_session

    app.dependency_overrides[get_db_session] = override_db
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client
