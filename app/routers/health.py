from fastapi import APIRouter, Request
from redis.asyncio import Redis
from sqlalchemy import text

from app.db import engine

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health(request: Request) -> dict:
    """Service health with Redis and DB status."""
    redis_status = "down"
    db_status = "down"

    redis: Redis | None = getattr(request.app.state, "redis", None)
    if redis:
        try:
            await redis.ping()
            redis_status = "up"
        except Exception:
            pass

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_status = "up"
    except Exception:
        pass

    overall = "ok" if (redis_status == "up" and db_status == "up") else "degraded"
    return {
        "status": overall,
        "redis": redis_status,
        "db": db_status,
    }
