import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.asyncio
async def test_health():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        r = await client.get("/api/v1/health")
        assert r.status_code == 200
        data = r.json()
        assert "status" in data
        assert data["status"] in ("ok", "degraded")
        assert "redis" in data
        assert "db" in data


@pytest.mark.asyncio
async def test_list_events_empty():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        r = await client.get("/api/v1/events")
        assert r.status_code == 200
        data = r.json()
        assert "data" in data
        assert "total" in data
        assert "limit" in data
        assert "offset" in data
        assert "has_more" in data
        assert isinstance(data["data"], list)
        assert r.headers.get("X-Cache") in ("HIT", "MISS")


@pytest.mark.asyncio
async def test_list_events_params():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        r = await client.get(
            "/api/v1/events",
            params={"symbols": "AAPL,MSFT", "event_type": "earnings", "limit": 10, "offset": 0},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["limit"] == 10
        assert data["offset"] == 0


@pytest.mark.asyncio
async def test_get_event_404():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        r = await client.get("/api/v1/events/00000000-0000-0000-0000-000000000000")
        assert r.status_code == 404


@pytest.mark.asyncio
async def test_sync_request_validation():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        r = await client.post("/api/v1/events/sync", json={})
        assert r.status_code == 422  # missing required 'symbols'


@pytest.mark.asyncio
async def test_sync_success():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        r = await client.post("/api/v1/events/sync", json={"symbols": ["AAPL"], "force": True})
        assert r.status_code == 200
        data = r.json()
        assert "status" in data
        assert "symbols_synced" in data
        assert "symbols_skipped" in data
        assert "events_created" in data
        assert "events_updated" in data
        assert "errors" in data
        assert data["status"] in ("completed", "partial", "failed")
