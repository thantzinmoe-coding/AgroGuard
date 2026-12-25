"""Shared pytest fixtures for backend unit and integration test suites."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pymongo import AsyncMongoClient
from pymongo.errors import ConnectionFailure

from app.core import mongo
from app.core.config import get_settings
from app.core.database import engine
from app.core.redis import close_redis_client
from app.main import app

REPO_ROOT = Path(__file__).resolve().parents[3]
TEST_MONGO_DB = "agroguard_test"


@pytest_asyncio.fixture
async def async_client() -> AsyncIterator[AsyncClient]:
    """Reusable ASGI AsyncClient bound to the FastAPI app."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


@pytest_asyncio.fixture
async def mongo_test_db(monkeypatch: pytest.MonkeyPatch):
    """Isolated throwaway MongoDB database; skips cleanly when MongoDB is not running."""
    client = AsyncMongoClient(
        get_settings().mongo_url,
        serverSelectionTimeoutMS=1500,
        tz_aware=True,
    )
    try:
        await client.admin.command("ping")
    except ConnectionFailure:
        await client.close()
        pytest.skip("MongoDB is not running")
    await client.drop_database(TEST_MONGO_DB)
    monkeypatch.setattr(mongo, "get_database", lambda: client[TEST_MONGO_DB])
    yield client[TEST_MONGO_DB]
    await client.drop_database(TEST_MONGO_DB)
    await client.close()


@pytest_asyncio.fixture(autouse=True)
async def _cleanup_redis_client() -> AsyncIterator[None]:
    """Close cached async Redis connections before each test's event loop closes."""
    yield
    await close_redis_client()


@pytest_asyncio.fixture
async def clean_pg_engine() -> AsyncIterator[None]:
    """Ensures asyncpg connections are closed before per-test Windows event loops close."""
    yield
    await engine.dispose()
