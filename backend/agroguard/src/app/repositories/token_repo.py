"""Redis-backed JWT session store: refresh rotation, JTI blacklist, and user token versions."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from redis.exceptions import RedisError

from app.core import redis as redis_store
from app.core.exceptions import ServiceUnavailableError

_CONSUME_REFRESH_LUA = """
local exists = redis.call('DEL', KEYS[1])
if exists == 1 then
    redis.call('SREM', KEYS[2], ARGV[1])
    return 1
end
return 0
"""


@contextmanager
def _redis_guard() -> Iterator[None]:
    try:
        yield
    except RedisError as exc:
        raise ServiceUnavailableError(redis_store.unavailable_detail(exc)) from exc


class TokenRepository:
    """Manages JWT access denylists, rotating refresh tokens, and user versions in Redis."""

    @staticmethod
    def _refresh_key(user_id: int, jti: str) -> str:
        return f"auth:refresh:{user_id}:{jti}"

    @staticmethod
    def _user_refresh_set_key(user_id: int) -> str:
        return f"auth:user_refresh_set:{user_id}"

    @staticmethod
    def _blacklist_key(jti: str) -> str:
        return f"auth:blacklist:{jti}"

    @staticmethod
    def _user_version_key(user_id: int) -> str:
        return f"auth:user_version:{user_id}"

    async def get_user_token_version(self, user_id: int) -> int:
        with _redis_guard():
            raw = await redis_store.get_redis().get(self._user_version_key(user_id))
        return int(raw) if raw is not None else 0

    async def store_refresh_token(self, *, user_id: int, jti: str, ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            return
        with _redis_guard():
            client = redis_store.get_redis()
            async with client.pipeline(transaction=True) as pipe:
                pipe.set(self._refresh_key(user_id, jti), "1", ex=ttl_seconds)
                pipe.sadd(self._user_refresh_set_key(user_id), jti)
                pipe.expire(self._user_refresh_set_key(user_id), ttl_seconds)
                await pipe.execute()

    async def consume_refresh_token(self, *, user_id: int, jti: str) -> bool:
        """Atomically verify and delete a single-use refresh token from Redis."""
        with _redis_guard():
            client = redis_store.get_redis()
            consumed = await client.eval(
                _CONSUME_REFRESH_LUA,
                2,
                self._refresh_key(user_id, jti),
                self._user_refresh_set_key(user_id),
                jti,
            )
        return bool(consumed)

    async def revoke_refresh_token(self, *, user_id: int, jti: str) -> None:
        with _redis_guard():
            client = redis_store.get_redis()
            async with client.pipeline(transaction=True) as pipe:
                pipe.delete(self._refresh_key(user_id, jti))
                pipe.srem(self._user_refresh_set_key(user_id), jti)
                await pipe.execute()

    async def blacklist_access_token(self, *, jti: str, remaining_ttl_seconds: int) -> None:
        if remaining_ttl_seconds <= 0:
            return
        with _redis_guard():
            await redis_store.get_redis().set(
                self._blacklist_key(jti),
                "1",
                ex=remaining_ttl_seconds,
            )

    async def is_access_token_revoked(
        self,
        *,
        user_id: int,
        jti: str,
        token_version: int,
    ) -> bool:
        """Check per-token JTI blacklist and per-user revocation version in one Redis round-trip."""
        with _redis_guard():
            client = redis_store.get_redis()
            async with client.pipeline(transaction=False) as pipe:
                pipe.exists(self._blacklist_key(jti))
                pipe.get(self._user_version_key(user_id))
                blacklisted, raw_version = await pipe.execute()
        if blacklisted:
            return True
        current_version = int(raw_version) if raw_version is not None else 0
        return current_version > token_version

    async def revoke_all_user_tokens(
        self,
        *,
        user_id: int,
        current_jti: str | None = None,
        current_remaining_ttl: int = 0,
    ) -> int:
        """Invalidate all access and refresh tokens for a user and return the new token version."""
        with _redis_guard():
            client = redis_store.get_redis()
            refresh_set_key = self._user_refresh_set_key(user_id)
            active_jtis = await client.smembers(refresh_set_key)

            async with client.pipeline(transaction=True) as pipe:
                pipe.incr(self._user_version_key(user_id))
                if active_jtis:
                    pipe.delete(*(self._refresh_key(user_id, item) for item in active_jtis))
                pipe.delete(refresh_set_key)
                if current_jti and current_remaining_ttl > 0:
                    pipe.set(self._blacklist_key(current_jti), "1", ex=current_remaining_ttl)
                results = await pipe.execute()
        return int(results[0])
