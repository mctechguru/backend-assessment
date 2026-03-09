import asyncio
from collections.abc import AsyncGenerator

import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.event import Base
from app.models import event as _event_models  # noqa: F401
from app.models import sync_state as _sync_state_models  # noqa: F401


@pytest_asyncio.fixture(scope="session")
def event_loop():
    """Session-scoped event loop so app lifespan and all tests share one loop."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


TEST_DATABASE_URL = "postgresql+asyncpg://assessment:assessment@localhost:5433/events_db"


@pytest_asyncio.fixture
async def db_engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    factory = async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
        await session.rollback()
