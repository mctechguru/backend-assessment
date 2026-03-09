from datetime import date
from unittest.mock import AsyncMock, patch

import pytest

from app.repositories import EventRepository, SyncStateRepository
from app.services.sync_service import run_sync


@pytest.mark.asyncio
async def test_run_sync_empty_symbols(db_session):
    result = await run_sync(db_session, [], force=True)
    assert result.status == "completed"
    assert result.symbols_synced == []
    assert result.symbols_skipped == []
    assert result.events_created == 0
    assert result.events_updated == 0
    assert result.errors == []


@pytest.mark.asyncio
async def test_run_sync_force_false_skips_recently_synced(db_session):
    # Mark AAPL as synced now
    sync_repo = SyncStateRepository(db_session)
    await sync_repo.mark_synced(["AAPL"])
    await db_session.flush()

    with patch("app.services.sync_service._fetch_provider_a", new_callable=AsyncMock, return_value=[]), patch(
        "app.services.sync_service._fetch_provider_b_all_pages", new_callable=AsyncMock, return_value=[]
    ):
        result = await run_sync(db_session, ["AAPL"], force=False)
    assert "AAPL" in result.symbols_skipped
    assert result.symbols_synced == []
    assert result.events_created == 0


@pytest.mark.asyncio
async def test_upsert_deduplication(db_session):
    """Two events with same (symbol, event_type, event_date) result in one row (update)."""
    event_repo = EventRepository(db_session)
    payload1 = {
        "symbol": "AAPL",
        "event_type": "earnings",
        "event_date": date(2026, 3, 15),
        "title": "Title A",
        "details": {"a": 1},
    }
    payload2 = {
        "symbol": "AAPL",
        "event_type": "earnings",
        "event_date": date(2026, 3, 15),
        "title": "Title B",
        "details": {"b": 2},
    }
    event1, created1 = await event_repo.upsert_event(payload1)
    assert created1 is True
    event2, created2 = await event_repo.upsert_event(payload2)
    assert created2 is False
    assert event1.id == event2.id
    assert event2.title == "Title B"
    assert event2.details == {"b": 2}
