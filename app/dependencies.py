from fastapi import Request
from redis.asyncio import Redis

from app.services.cache import CacheService


def get_redis(request: Request) -> Redis | None:
    return getattr(request.app.state, "redis", None)


def get_cache(request: Request) -> CacheService | None:
    redis = get_redis(request)
    return CacheService(redis) if redis else None
