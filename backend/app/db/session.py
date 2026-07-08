"""Database session factories — sync and async.

Most of the existing ingestion activity code uses sync sessions. New code
(ingestion activities going forward, admin repository, auth) uses async.
Both engines share the same DATABASE_URL; asyncpg is the async driver.
"""

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import sessionmaker, Session

from app.core.config import settings


# === Sync (legacy, kept for non-async code paths) ===
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    echo=False,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# === Async (new code uses this) ===
# Convert the sync URL to an asyncpg URL if the user provided a sync one.
_async_url = settings.DATABASE_URL
if _async_url.startswith("postgresql://"):
    _async_url = _async_url.replace("postgresql://", "postgresql+asyncpg://", 1)
elif _async_url.startswith("postgres://"):
    _async_url = _async_url.replace("postgres://", "postgresql+asyncpg://", 1)

async_engine = create_async_engine(
    _async_url,
    pool_pre_ping=True,
    echo=False,
)
AsyncSessionLocal = async_sessionmaker(
    async_engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


async def get_async_db() -> AsyncSession:
    """FastAPI dependency that yields an async session."""
    async with AsyncSessionLocal() as session:
        yield session
