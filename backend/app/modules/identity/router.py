"""identity.router: FastAPI HTTP endpoints for Pi authentication and session state."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.contracts import (
    IdentityUserDTO,
    OrgMembershipLookup,
    get_app_settings,
    get_current_user,
)
from app.modules.identity.pi_client import HttpPiPlatformVerifier, PiPlatformVerifier
from app.modules.identity.schemas import (
    AuthLoginResponse,
    AuthMeResponse,
    DevMockAuthRequest,
    OrganizationSummary,
    PiAuthRequest,
    UserPublic,
)
from app.modules.identity.service import authenticate_dev_mock, authenticate_with_pi
from app.shared.config import Settings
from app.shared.database import get_db_session
from app.shared.rate_limit import rate_limiter


def get_pi_verifier(
    settings: Settings = Depends(get_app_settings),
) -> PiPlatformVerifier:
    """Provide the Pi Platform verifier instance (overridable in tests)."""
    return HttpPiPlatformVerifier(base_url=settings.pi_api_base_url)


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.env != "development",
        max_age=settings.session_expire_minutes * 60,
        path="/",
    )


def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def build_identity_router(settings: Settings) -> APIRouter:
    """Create the identity router, gating dev-mock login strictly to development."""
    router = APIRouter(prefix="/auth", tags=["auth"])

    @router.post(
        "/pi",
        response_model=AuthLoginResponse,
        status_code=status.HTTP_200_OK,
    )
    async def login_with_pi(
        payload: PiAuthRequest,
        request: Request,
        response: Response,
        session: AsyncSession = Depends(get_db_session),
        verifier: PiPlatformVerifier = Depends(get_pi_verifier),
        cfg: Settings = Depends(get_app_settings),
    ) -> AuthLoginResponse:
        """Verify Pi SDK access token via Pi Platform /v2/me and issue session cookie."""
        rate_limiter.check(f"auth:pi:{_get_client_ip(request)}", max_requests=20, window_seconds=60)
        user_dto, session_token = await authenticate_with_pi(
            session=session,
            access_token=payload.access_token,
            verifier=verifier,
            settings=cfg,
        )
        _set_session_cookie(response, session_token, cfg)
        return AuthLoginResponse(user=UserPublic.model_validate(user_dto))

    @router.get(
        "/me",
        response_model=AuthMeResponse,
        status_code=status.HTTP_200_OK,
    )
    async def get_me(
        request: Request,
        current_user: IdentityUserDTO = Depends(get_current_user),
        session: AsyncSession = Depends(get_db_session),
    ) -> AuthMeResponse:
        """Return the authenticated user profile and organization memberships."""
        lookup: OrgMembershipLookup | None = getattr(
            request.app.state, "org_membership_lookup", None
        )
        orgs: list[OrganizationSummary] = []
        if lookup is not None:
            summaries = await lookup(session, current_user.id)
            orgs = [
                OrganizationSummary(
                    organization_id=item.organization_id,
                    name=item.name,
                    slug=item.slug,
                    role=item.role,
                    plan=item.plan,
                )
                for item in summaries
            ]
        return AuthMeResponse(
            user=UserPublic.model_validate(current_user),
            organizations=orgs,
        )

    @router.post(
        "/logout",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    async def logout(
        response: Response,
        _current_user: IdentityUserDTO = Depends(get_current_user),
        cfg: Settings = Depends(get_app_settings),
    ) -> None:
        """Clear the authenticated session cookie."""
        response.delete_cookie(
            key=cfg.session_cookie_name,
            path="/",
            httponly=True,
            samesite="lax",
            secure=cfg.env != "development",
        )

    if settings.env == "development" and settings.enable_dev_mock_auth:

        @router.post(
            "/dev-mock",
            response_model=AuthLoginResponse,
            status_code=status.HTTP_200_OK,
        )
        async def dev_mock_login(
            payload: DevMockAuthRequest,
            response: Response,
            session: AsyncSession = Depends(get_db_session),
            cfg: Settings = Depends(get_app_settings),
        ) -> AuthLoginResponse:
            """Development-only mock Pi sign-in for local browser testing."""
            user_dto, session_token = await authenticate_dev_mock(
                session=session,
                pi_uid=payload.pi_uid,
                pi_username=payload.pi_username,
                settings=cfg,
            )
            _set_session_cookie(response, session_token, cfg)
            return AuthLoginResponse(user=UserPublic.model_validate(user_dto))

    return router
