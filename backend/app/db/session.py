"""Async engine + session management.

SQLAlchemy 2 async engine and sessionmaker, plus the request-scoped
`get_session` dependency and lifespan-friendly connection helpers.

Async-first per ADR-002: the whole request path is `async def`, so DB access
uses `AsyncSession`. The engine is created lazily and held as a module
singleton, initialized during application lifespan startup.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings
from app.core.logging import get_logger

_logger = get_logger(__name__)

_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def init_engine(settings: Settings) -> AsyncEngine:
    """Create the async engine + sessionmaker. Called once during startup."""

    global _engine, _sessionmaker
    if _engine is not None:
        return _engine

    _engine = create_async_engine(
        settings.database.url,
        echo=settings.database.echo,
        pool_size=settings.database.pool_size,
        max_overflow=settings.database.max_overflow,
        pool_timeout=settings.database.pool_timeout,
        pool_pre_ping=True,  # transparently recycle stale connections
    )
    _sessionmaker = async_sessionmaker(
        bind=_engine,
        expire_on_commit=False,
        autoflush=False,
    )
    _logger.info("database engine initialized")
    return _engine


async def dispose_engine() -> None:
    """Dispose the engine and its connection pool. Called during shutdown."""

    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
        _logger.info("database engine disposed")
    _engine = None
    _sessionmaker = None


def get_engine() -> AsyncEngine:
    if _engine is None:
        raise RuntimeError("Database engine not initialized. Call init_engine() first.")
    return _engine


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    if _sessionmaker is None:
        raise RuntimeError("Database engine not initialized. Call init_engine() first.")
    return _sessionmaker


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding a request-scoped session.

    Commits on success, rolls back on exception, always closes. Handlers never
    construct sessions directly — they depend on this so transaction lifecycle
    is enforced in exactly one place (docs/03 §5, single-place-for-DB-access).
    """

    session = get_sessionmaker()()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


async def check_database(engine: AsyncEngine) -> bool:
    """Lightweight connectivity probe for the readiness endpoint."""

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001 — readiness must never raise
        _logger.warning("database readiness check failed", exc_info=True)
        return False
