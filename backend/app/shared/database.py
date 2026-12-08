"""Async SQLAlchemy engine, session factory, and declarative base."""

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.shared.config import get_settings


class Base(DeclarativeBase):
    """Shared declarative base for domain ORM models."""


def create_engine_and_sessionmaker(
    database_url: str | None = None,
) -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """Create an async SQLAlchemy engine and session factory."""
    url = database_url or get_settings().database_url
    engine = create_async_engine(url, pool_pre_ping=True, future=True)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    return engine, session_factory


_engine, _session_factory = create_engine_and_sessionmaker()


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return the configured async session factory for background tasks."""
    return _session_factory


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """Yield an async database session for FastAPI dependencies."""
    async with _session_factory() as session:
        yield session


async def check_database_health(session: AsyncSession) -> tuple[bool, bool]:
    """Return (db_connected, pgvector_enabled) status flags."""
    await session.execute(text("SELECT 1"))
    result = await session.execute(
        text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
    )
    pgvector_enabled = bool(result.scalar())
    return True, pgvector_enabled
