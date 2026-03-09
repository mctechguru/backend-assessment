from datetime import date
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories import EventRepository
from app.schemas.event import EventListResponse, EventResponse


class EventService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = EventRepository(session)

    async def get_event(self, event_id: UUID) -> EventResponse | None:
        event = await self._repo.get_by_id(event_id)
        if not event:
            return None
        return EventResponse.model_validate(event)

    async def list_events(
        self,
        *,
        symbols: list[str] | None = None,
        event_type: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> EventListResponse:
        events, total = await self._repo.list_events(
            symbols=symbols,
            event_type=event_type,
            from_date=from_date,
            to_date=to_date,
            limit=limit,
            offset=offset,
        )
        data = [EventResponse.model_validate(e) for e in events]
        return EventListResponse(
            data=data,
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + len(data)) < total,
        )
