"""MongoDB access for health updates, photos (GridFS), and chat history.

Health updates (and their photos, stored in GridFS) and chat messages live in
MongoDB, separate from the PostgreSQL database that backs the rest of the API.
The client is created lazily so the API still starts — and every non-Mongo route
still works — when MongoDB isn't running.
"""

from __future__ import annotations

import asyncio
from functools import lru_cache

from gridfs import AsyncGridFSBucket
from pymongo import AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings

HEALTH_UPDATES = "health_updates"
IMAGE_BUCKET = "health_images"
CHAT_MESSAGES = "chat_messages"


@lru_cache(maxsize=1)
def _client() -> AsyncMongoClient:
    # A short server-selection timeout turns "Mongo isn't running" into a
    # quick, clear 503 instead of a 30-second hang.
    return AsyncMongoClient(get_settings().mongo_url, serverSelectionTimeoutMS=3000, tz_aware=True)


def get_database() -> AsyncDatabase:
    return _client()[get_settings().mongo_database]


def health_updates() -> AsyncCollection:
    return get_database()[HEALTH_UPDATES]


def chat_messages() -> AsyncCollection:
    return get_database()[CHAT_MESSAGES]


def image_bucket() -> AsyncGridFSBucket:
    return AsyncGridFSBucket(get_database(), bucket_name=IMAGE_BUCKET)


async def check_mongo_ready(timeout_s: float = 2.0) -> tuple[bool, str]:
    """Verify MongoDB connectivity for readiness probes."""
    try:
        async with asyncio.timeout(timeout_s):
            await get_database().command("ping")
        return True, "ok"
    except Exception as exc:
        return False, f"unavailable: {type(exc).__name__}"


async def close_mongo_client() -> None:
    if _client.cache_info().currsize:
        client = _client()
        _client.cache_clear()
        await client.close()


def unavailable_detail(error: BaseException | None = None) -> str:
    """What to tell the user when a MongoDB call fails, naming the likely fix."""
    text = str(error or "")
    if "TLSV1_ALERT_INTERNAL_ERROR" in text.upper():
        # Atlas ends the TLS handshake this way when the caller's IP is not allowed.
        return (
            "MongoDB Atlas refused the connection. Add this computer's IP address under "
            "Network Access in Atlas, then try again."
        )
    if "authentication failed" in text.lower() or "bad auth" in text.lower():
        return "MongoDB rejected the user name or password in AGROGUARD_MONGO_URL."
    url = get_settings().mongo_url
    if "localhost" in url or "127.0.0.1" in url:
        return (
            "MongoDB is not reachable. Start it with `docker compose up -d mongo` "
            "from the workspace root."
        )
    return "MongoDB is not reachable. Check AGROGUARD_MONGO_URL and your network."
