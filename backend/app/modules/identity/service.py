"""identity.service: Pi authentication orchestration, user upsert, and JWT sessions."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from fastapi import status
from jwt import PyJWTError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.contracts import IdentityUserDTO
from app.modules.identity.models import User
from app.modules.identity.pi_client import PiPlatformVerifier
from app.shared.config import Settings
from app.shared.errors import AppError

JWT_ISSUER = "picare-ai"
JWT_ALGORITHM = "HS256"


def _to_dto(user: User) -> IdentityUserDTO:
    return IdentityUserDTO(
        id=user.id,
        pi_uid=user.pi_uid,
        pi_username=user.pi_username,
        is_active=user.is_active,
    )


def create_session_token(user_id: UUID, pi_uid: str, settings: Settings) -> str:
    """Create a signed HS256 JWT session token."""
    now = datetime.now(UTC)
    exp = now + timedelta(minutes=settings.session_expire_minutes)
    payload = {
        "sub": str(user_id),
        "pi_uid": pi_uid,
        "iss": JWT_ISSUER,
        "iat": now,
        "exp": exp,
    }
    return jwt.encode(payload, settings.session_secret_key, algorithm=JWT_ALGORITHM)


def decode_session_token(token: str, settings: Settings) -> UUID:
    """Decode and validate an HS256 JWT session token, returning the user UUID."""
    try:
        payload = jwt.decode(
            token,
            settings.session_secret_key,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            options={"require": ["exp", "sub", "iss"]},
        )
        return UUID(str(payload["sub"]))
    except (PyJWTError, KeyError, ValueError) as exc:
        raise AppError(
            code="UNAUTHORIZED",
            message="Session token is invalid or expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc


async def upsert_pi_user(
    session: AsyncSession,
    pi_uid: str,
    pi_username: str,
) -> IdentityUserDTO:
    """Create or update a Pioneer user record from verified Pi identity fields."""
    clean_uid = pi_uid.strip()
    clean_username = pi_username.strip()
    now = datetime.now(UTC)

    result = await session.execute(select(User).where(User.pi_uid == clean_uid))
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            pi_uid=clean_uid,
            pi_username=clean_username,
            is_active=True,
            last_login_at=now,
        )
        session.add(user)
    else:
        if not user.is_active:
            raise AppError(
                code="USER_INACTIVE",
                message="This account has been deactivated.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        user.pi_username = clean_username
        user.last_login_at = now

    await session.commit()
    await session.refresh(user)
    return _to_dto(user)


async def authenticate_with_pi(
    session: AsyncSession,
    access_token: str,
    verifier: PiPlatformVerifier,
    settings: Settings,
) -> tuple[IdentityUserDTO, str]:
    """Verify Pi access token via Pi Platform and return (user, session_jwt)."""
    pi_user = await verifier.verify_access_token(access_token)
    user_dto = await upsert_pi_user(
        session=session,
        pi_uid=pi_user.uid,
        pi_username=pi_user.username,
    )
    session_token = create_session_token(user_dto.id, user_dto.pi_uid, settings)
    return user_dto, session_token


async def authenticate_dev_mock(
    session: AsyncSession,
    pi_uid: str,
    pi_username: str,
    settings: Settings,
) -> tuple[IdentityUserDTO, str]:
    """Authenticate a mock Pioneer strictly in local development mode."""
    if settings.env != "development" or not settings.enable_dev_mock_auth:
        raise AppError(
            code="DEV_MOCK_DISABLED",
            message="Development mock authentication is disabled.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    user_dto = await upsert_pi_user(
        session=session,
        pi_uid=pi_uid,
        pi_username=pi_username,
    )
    session_token = create_session_token(user_dto.id, user_dto.pi_uid, settings)
    return user_dto, session_token


async def resolve_user_from_session_token(
    session: AsyncSession,
    token: str,
    settings: Settings,
) -> IdentityUserDTO:
    """Validate session JWT and load active user from database."""
    user_id = decode_session_token(token, settings)
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise AppError(
            code="UNAUTHORIZED",
            message="Authenticated user no longer exists.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if not user.is_active:
        raise AppError(
            code="USER_INACTIVE",
            message="This account has been deactivated.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return _to_dto(user)


async def get_user_by_pi_username(
    session: AsyncSession,
    pi_username: str,
) -> IdentityUserDTO | None:
    """Lookup an active Pioneer user case-insensitively by pi_username."""
    normalized = pi_username.strip().lower()
    if not normalized:
        return None
    result = await session.execute(
        select(User).where(func.lower(User.pi_username) == normalized, User.is_active.is_(True))
    )
    user = result.scalar_one_or_none()
    return _to_dto(user) if user is not None else None


async def get_users_by_ids(
    session: AsyncSession,
    user_ids: list[UUID],
) -> dict[UUID, IdentityUserDTO]:
    """Batch-load users by UUID without exposing ORM models outside identity."""
    if not user_ids:
        return {}
    result = await session.execute(select(User).where(User.id.in_(user_ids)))
    users = result.scalars().all()
    return {user.id: _to_dto(user) for user in users}
