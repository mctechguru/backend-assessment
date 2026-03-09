from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis.asyncio import Redis

from app.config import settings
from app.db import init_db, engine
from app.routers import events, health


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        await redis.ping()
    except Exception:
        redis = None
    app.state.redis = redis
    yield
    if redis:
        await redis.aclose()
    await engine.dispose()


app = FastAPI(
    title="Market Events Service",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(events.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")
