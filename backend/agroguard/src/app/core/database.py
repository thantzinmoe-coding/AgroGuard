from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def make_sync_database_url(database_url: str) -> str:
    """Return a psycopg sync PostgreSQL URL suitable for Alembic migrations."""
    url = make_url(database_url)
    if not url.drivername.startswith("postgres"):
        raise ValueError("AGROGUARD_DATABASE_URL must be a PostgreSQL connection URL")

    return url.set(drivername="postgresql+psycopg").render_as_string(hide_password=False)


def make_async_database_url(database_url: str) -> URL:
    """Return an asyncpg PostgreSQL URL compatible with managed Postgres providers."""
    url = make_url(database_url)
    if not url.drivername.startswith("postgres"):
        raise ValueError("AGROGUARD_DATABASE_URL must be a PostgreSQL connection URL")

    query = dict(url.query)
    # Neon appends channel_binding=require, which asyncpg.connect() rejects.
    query.pop("channel_binding", None)
    sslmode = query.pop("sslmode", None)
    if sslmode and "ssl" not in query:
        query["ssl"] = sslmode

    return url.set(drivername="postgresql+asyncpg", query=query)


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


async def check_database_ready(timeout_s: float = 3.0) -> tuple[bool, str]:
    """Verify PostgreSQL connectivity for readiness probes."""
    try:
        async with asyncio.timeout(timeout_s):
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        return True, "ok"
    except Exception as exc:
        return False, f"unavailable: {type(exc).__name__}"


async def dispose_engine() -> None:
    await engine.dispose()


def utcnow() -> datetime:
    return datetime.now(UTC)


__all__ = [
    "Base",
    "check_database_ready",
    "dispose_engine",
    "engine",
    "get_db_session",
    "make_async_database_url",
    "make_sync_database_url",
    "session_factory",
    "utcnow",
]
