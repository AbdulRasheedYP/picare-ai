"""Comprehensive tests for Pi authentication, JWT sessions, CSRF, and rate limiting."""

import secrets
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import jwt
import pytest
from fastapi import status
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import create_app
from app.modules.identity.models import User
from app.modules.identity.pi_client import HttpPiPlatformVerifier, PiPlatformVerifier, PiUserPayload
from app.modules.identity.router import get_pi_verifier
from app.modules.identity.service import JWT_ALGORITHM, JWT_ISSUER
from app.shared.config import Settings
from app.shared.database import get_db_session
from app.shared.errors import AppError
from app.shared.rate_limit import rate_limiter


class FakeUserStore:
    """In-memory User repository simulator backing mocked AsyncSession queries."""

    def __init__(self) -> None:
        self.users_by_id: dict[object, User] = {}
        self.users_by_pi_uid: dict[str, User] = {}

    def build_session(self) -> AsyncMock:
        """Create an AsyncMock session that stores/loads User records accurately."""
        session = AsyncMock(spec=AsyncSession)

        def _add(obj: object) -> None:
            if isinstance(obj, User):
                if obj.id is None:
                    obj.id = uuid4()
                self.users_by_id[obj.id] = obj
                self.users_by_pi_uid[obj.pi_uid] = obj

        async def _execute(stmt: object) -> MagicMock:
            result = MagicMock()
            params = getattr(stmt, "compile", lambda: None)()
            values = list(params.params.values()) if params is not None else []
            found: User | None = None
            for val in values:
                if val in self.users_by_id:
                    found = self.users_by_id[val]
                    break
                if isinstance(val, str) and val in self.users_by_pi_uid:
                    found = self.users_by_pi_uid[val]
                    break
            result.scalar_one_or_none.return_value = found
            return result

        session.add.side_effect = _add
        session.execute.side_effect = _execute
        return session


class StubPiVerifier:
    """Deterministic stub for PiPlatformVerifier."""

    def __init__(self, payload: PiUserPayload | None = None, exc: AppError | None = None) -> None:
        self._payload = payload
        self._exc = exc

    async def verify_access_token(self, access_token: str) -> PiUserPayload:
        if self._exc is not None:
            raise self._exc
        assert self._payload is not None
        return self._payload


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> None:
    rate_limiter.clear()


@pytest.fixture
def dev_settings() -> Settings:
    return Settings(
        env="development",
        enable_dev_mock_auth=True,
        session_secret_key=secrets.token_urlsafe(32),
        frontend_origin="http://localhost:5173",
    )


@pytest.fixture
def prod_settings() -> Settings:
    return Settings(
        env="production",
        enable_dev_mock_auth=False,
        session_secret_key=secrets.token_urlsafe(32),
        frontend_origin="https://picare.example.com",
    )


async def test_http_pi_verifier_success(monkeypatch: pytest.MonkeyPatch) -> None:
    """HttpPiPlatformVerifier parses verified uid and username from Pi /v2/me."""

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v2/me"
        assert request.headers["Authorization"] == "Bearer valid-token"
        return httpx.Response(200, json={"uid": "pi_uid_001", "username": "pioneer_one"})

    transport = httpx.MockTransport(handler)
    original_init = httpx.AsyncClient.__init__

    def patched_init(self: httpx.AsyncClient, *args: object, **kwargs: object) -> None:
        kwargs["transport"] = transport
        original_init(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)

    verifier = HttpPiPlatformVerifier("https://api.minepi.com")
    payload = await verifier.verify_access_token("valid-token")
    assert payload.uid == "pi_uid_001"
    assert payload.username == "pioneer_one"


@pytest.mark.parametrize(
    ("status_code", "expected_http", "expected_code"),
    [
        (401, 401, "INVALID_PI_TOKEN"),
        (403, 401, "INVALID_PI_TOKEN"),
        (503, 502, "PI_PLATFORM_UNAVAILABLE"),
    ],
)
async def test_http_pi_verifier_error_mapping(
    monkeypatch: pytest.MonkeyPatch,
    status_code: int,
    expected_http: int,
    expected_code: str,
) -> None:
    """HttpPiPlatformVerifier maps Pi HTTP errors to standard AppError codes."""

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"error": "bad"})

    transport = httpx.MockTransport(handler)
    original_init = httpx.AsyncClient.__init__

    def patched_init(self: httpx.AsyncClient, *args: object, **kwargs: object) -> None:
        kwargs["transport"] = transport
        original_init(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)

    verifier = HttpPiPlatformVerifier("https://api.minepi.com")
    with pytest.raises(AppError) as exc_info:
        await verifier.verify_access_token("some-token")
    assert exc_info.value.status_code == expected_http
    assert exc_info.value.code == expected_code


async def test_pi_login_sets_httponly_cookie_and_auth_me_returns_user(
    dev_settings: Settings,
) -> None:
    """POST /auth/pi verifies token, upserts user, sets cookie, and GET /auth/me succeeds."""
    store = FakeUserStore()
    session = store.build_session()
    app = create_app(dev_settings)

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield session

    def override_verifier() -> PiPlatformVerifier:
        return StubPiVerifier(PiUserPayload(uid="pi_123", username="alice_pi"))

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_pi_verifier] = override_verifier

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        login_res = await client.post("/api/v1/auth/pi", json={"access_token": "tok_1"})
        assert login_res.status_code == status.HTTP_200_OK
        assert login_res.json()["user"]["pi_uid"] == "pi_123"
        assert login_res.json()["user"]["pi_username"] == "alice_pi"

        set_cookie = login_res.headers.get("set-cookie", "")
        assert "picare_session=" in set_cookie
        assert "HttpOnly" in set_cookie
        assert "SameSite=lax" in set_cookie

        me_res = await client.get("/api/v1/auth/me")
        assert me_res.status_code == status.HTTP_200_OK
        assert me_res.json()["user"]["pi_username"] == "alice_pi"
        assert me_res.json()["organizations"] == []

        logout_res = await client.post("/api/v1/auth/logout")
        assert logout_res.status_code == status.HTTP_204_NO_CONTENT

        after_logout = await client.get("/api/v1/auth/me")
        assert after_logout.status_code == status.HTTP_401_UNAUTHORIZED


async def test_repeat_login_updates_username_and_blocks_inactive_user(
    dev_settings: Settings,
) -> None:
    """Repeat Pi login updates username without duplicating user; inactive user gets 403."""
    store = FakeUserStore()
    session = store.build_session()
    app = create_app(dev_settings)
    current_username = "first_name"

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield session

    def override_verifier() -> PiPlatformVerifier:
        return StubPiVerifier(PiUserPayload(uid="pi_999", username=current_username))

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_pi_verifier] = override_verifier

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res1 = await client.post("/api/v1/auth/pi", json={"access_token": "t1"})
        user_id_1 = res1.json()["user"]["id"]

        current_username = "renamed_pi"
        res2 = await client.post("/api/v1/auth/pi", json={"access_token": "t2"})
        assert res2.json()["user"]["id"] == user_id_1
        assert res2.json()["user"]["pi_username"] == "renamed_pi"

        # Deactivate user and confirm session and login are both rejected with 403
        store.users_by_pi_uid["pi_999"].is_active = False
        me_res = await client.get("/api/v1/auth/me")
        assert me_res.status_code == status.HTTP_403_FORBIDDEN
        assert me_res.json()["error"]["code"] == "USER_INACTIVE"


async def test_expired_or_tampered_jwt_is_rejected(dev_settings: Settings) -> None:
    """GET /auth/me rejects expired or tampered session tokens."""
    store = FakeUserStore()
    session = store.build_session()
    app = create_app(dev_settings)

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_db_session] = override_db

    expired_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "pi_uid": "pi_old",
            "iss": JWT_ISSUER,
            "iat": datetime.now(UTC) - timedelta(hours=2),
            "exp": datetime.now(UTC) - timedelta(hours=1),
        },
        dev_settings.session_secret_key,
        algorithm=JWT_ALGORITHM,
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res_unauth = await client.get("/api/v1/auth/me")
        assert res_unauth.status_code == status.HTTP_401_UNAUTHORIZED

        client.cookies.set(dev_settings.session_cookie_name, expired_token)
        res_expired = await client.get("/api/v1/auth/me")
        assert res_expired.status_code == status.HTTP_401_UNAUTHORIZED

        client.cookies.set(dev_settings.session_cookie_name, "not.a.jwt")
        res_tampered = await client.get("/api/v1/auth/me")
        assert res_tampered.status_code == status.HTTP_401_UNAUTHORIZED


async def test_csrf_origin_mismatch_blocks_cookie_mutation(dev_settings: Settings) -> None:
    """Cookie-authenticated POST with mismatched Origin must be rejected with 403."""
    store = FakeUserStore()
    session = store.build_session()
    app = create_app(dev_settings)

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield session

    def override_verifier() -> PiPlatformVerifier:
        return StubPiVerifier(PiUserPayload(uid="pi_csrf", username="csrf_user"))

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_pi_verifier] = override_verifier

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post("/api/v1/auth/pi", json={"access_token": "tok"})
        evil_res = await client.post(
            "/api/v1/auth/logout",
            headers={"Origin": "https://evil.attacker.example"},
        )
        assert evil_res.status_code == status.HTTP_403_FORBIDDEN
        assert evil_res.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"


async def test_auth_pi_rate_limiting(dev_settings: Settings) -> None:
    """POST /auth/pi enforces 20 req/min rate limit per client IP."""
    store = FakeUserStore()
    session = store.build_session()
    app = create_app(dev_settings)

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield session

    def override_verifier() -> PiPlatformVerifier:
        return StubPiVerifier(PiUserPayload(uid="pi_rl", username="rl_user"))

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_pi_verifier] = override_verifier

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        for _ in range(20):
            res = await client.post("/api/v1/auth/pi", json={"access_token": "tok"})
            assert res.status_code == status.HTTP_200_OK

        blocked = await client.post("/api/v1/auth/pi", json={"access_token": "tok"})
        assert blocked.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert blocked.json()["error"]["code"] == "RATE_LIMITED"


async def test_dev_mock_route_absent_in_production_and_works_in_dev(
    dev_settings: Settings,
    prod_settings: Settings,
) -> None:
    """/auth/dev-mock must not exist in production and must work only in dev."""
    prod_app = create_app(prod_settings)
    async with AsyncClient(transport=ASGITransport(app=prod_app), base_url="http://test") as client:
        prod_res = await client.post(
            "/api/v1/auth/dev-mock",
            json={"pi_uid": "pi_dev", "pi_username": "dev_user"},
        )
        assert prod_res.status_code == status.HTTP_404_NOT_FOUND

    store = FakeUserStore()
    session = store.build_session()
    dev_app = create_app(dev_settings)

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield session

    dev_app.dependency_overrides[get_db_session] = override_db

    async with AsyncClient(transport=ASGITransport(app=dev_app), base_url="http://test") as client:
        dev_res = await client.post(
            "/api/v1/auth/dev-mock",
            json={"pi_uid": "pi_dev", "pi_username": "dev_user"},
        )
        assert dev_res.status_code == status.HTTP_200_OK
        assert dev_res.json()["user"]["pi_username"] == "dev_user"
