from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.dependencies import get_cache
from app.schemas.event import EVENT_TYPE_VALUES, EventListResponse, EventResponse
from app.schemas.sync import SyncRequest, SyncResponse
from app.services.cache import CacheService
from app.services.event_service import EventService
from app.services.sync_service import run_sync

router = APIRouter(prefix="/events", tags=["events"])


def _parse_symbols(s: str | None) -> list[str] | None:
    if s is None or not s.strip():
        return None
    return [x.strip().upper() for x in s.split(",") if x.strip()]


@router.get("")
async def list_events(
    request: Request,
    symbols: str | None = Query(None, description="Comma-separated symbols"),
    event_type: str | None = Query(None, description="earnings | dividend | economic | split"),
    from_date: date | None = Query(None, description="YYYY-MM-DD"),
    to_date: date | None = Query(None, description="YYYY-MM-DD"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    cache: CacheService | None = Depends(get_cache),
    session: AsyncSession = Depends(get_session),
) -> Response:
    symbols_list = _parse_symbols(symbols)
    if event_type and event_type not in EVENT_TYPE_VALUES:
        event_type = None

    cache_key = None
    if cache:
        cache_key = CacheService.list_key(
            symbols_list,
            event_type,
            from_date.isoformat() if from_date else None,
            to_date.isoformat() if to_date else None,
            limit,
            offset,
        )
        cached = await cache.get_events_list(cache_key)
        if cached is not None:
            return Response(
                content=cached,
                media_type="application/json",
                headers={"X-Cache": "HIT"},
            )

    event_service = EventService(session)
    list_response = await event_service.list_events(
        symbols=symbols_list,
        event_type=event_type,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )
    body = list_response.model_dump_json()

    if cache and cache_key:
        await cache.set_events_list(cache_key, body)

    return Response(
        content=body,
        media_type="application/json",
        headers={"X-Cache": "MISS"},
    )


@router.get("/{event_id}")
async def get_event(
    event_id: UUID,
    request: Request,
    cache: CacheService | None = Depends(get_cache),
    session: AsyncSession = Depends(get_session),
) -> Response:
    if cache:
        cached = await cache.get_event(event_id)
        if cached is not None:
            return Response(
                content=cached,
                media_type="application/json",
                headers={"X-Cache": "HIT"},
            )

    event_service = EventService(session)
    event_response = await event_service.get_event(event_id)
    if event_response is None:
        raise HTTPException(status_code=404, detail="Event not found")

    body = event_response.model_dump_json()
    if cache:
        await cache.set_event(event_id, body)

    return Response(
        content=body,
        media_type="application/json",
        headers={"X-Cache": "MISS"},
    )


@router.post("/sync", response_model=SyncResponse)
async def sync_events(
    body: SyncRequest,
    session: AsyncSession = Depends(get_session),
) -> SyncResponse:
    return await run_sync(session, body.symbols, body.force)
