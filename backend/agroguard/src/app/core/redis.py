"""Async Redis client for JWT refresh token rotation and access token revocation."""

from __future__ import annotations

import asyncio

from redis.asyncio import Redis

from app.core.config import get_settings

_redis_client: Redis | None = None
_redis_loop: asyncio.AbstractEventLoop | None = None


def get_redis() -> Redis:
    """Return an async Redis client bound to the active event loop."""
    global _redis_client, _redis_loop
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None

    if _redis_client is None or (current_loop is not None and _redis_loop is not current_loop):
        _redis_client = Redis.from_url(
            get_settings().redis_url,
            decode_responses=True,
            socket_connect_timeout=2.0,
            socket_timeout=2.0,
        )
        _redis_loop = current_loop
    return _redis_client


async def check_redis_ready(timeout_s: float = 2.0) -> tuple[bool, str]:
    """Verify Redis connectivity for readiness probes."""
    try:
        async with asyncio.timeout(timeout_s):
            ok = await get_redis().ping()
        return (True, "ok") if ok else (False, "unavailable: ping failed")
    except Exception as exc:
        return False, f"unavailable: {type(exc).__name__}"


async def close_redis_client() -> None:
    global _redis_client, _redis_loop
    client = _redis_client
    _redis_client = None
    _redis_loop = None
    if client is not None:
        await client.aclose()


def unavailable_detail(error: BaseException | None = None) -> str:
    """Actionable error message when Redis cannot be reached."""
    text = str(error or "")
    if (
        "authentication" in text.lower()
        or "noauth" in text.lower()
        or "wrongpass" in text.lower()
    ):
        return "Redis rejected authentication in AGROGUARD_REDIS_URL."
    url = get_settings().redis_url
    if "localhost" in url or "127.0.0.1" in url:
        return (
            "Redis is not reachable. Start it with `docker compose up -d redis` "
            "from the workspace root."
        )
    return "Redis is not reachable. Check AGROGUARD_REDIS_URL and your network."
