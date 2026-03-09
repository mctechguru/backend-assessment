import hashlib
import json
from uuid import UUID

from redis.asyncio import Redis

from app.config import settings


def _list_cache_key(symbols: list[str] | None, event_type: str | None, from_date: str | None, to_date: str | None, limit: int, offset: int) -> str:
    parts = [
        ",".join(sorted(symbols or [])) or "*",
        event_type or "*",
        from_date or "*",
        to_date or "*",
        str(limit),
        str(offset),
    ]
    h = hashlib.sha256("|".join(parts).encode()).hexdigest()
    return f"events:list:{h}"


def _event_cache_key(event_id: UUID) -> str:
    return f"event:{event_id}"


class CacheService:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis
        self._ttl = settings.cache_ttl_seconds

    async def get_events_list(self, key: str) -> str | None:
        return await self._redis.get(key)

    async def set_events_list(self, key: str, payload: str) -> None:
        await self._redis.setex(key, self._ttl, payload)

    async def get_event(self, event_id: UUID) -> str | None:
        return await self._redis.get(_event_cache_key(event_id))

    async def set_event(self, event_id: UUID, payload: str) -> None:
        await self._redis.setex(_event_cache_key(event_id), self._ttl, payload)

    @staticmethod
    def list_key(symbols: list[str] | None, event_type: str | None, from_date: str | None, to_date: str | None, limit: int, offset: int) -> str:
        return _list_cache_key(symbols, event_type, from_date, to_date, limit, offset)
