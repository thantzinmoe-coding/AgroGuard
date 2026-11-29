from collections.abc import AsyncIterator
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.urls import make_async_database_url, make_sync_database_url

__all__ = [
    "engine",
    "get_db_session",
    "make_async_database_url",
    "make_sync_database_url",
    "session_factory",
    "utcnow",
]

settings = get_settings()

_async_url = make_async_database_url(settings.database_url)

engine = create_async_engine(
    _async_url,
    pool_pre_ping=True,
)
session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db_session() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


def utcnow() -> datetime:
    return datetime.now(UTC)
