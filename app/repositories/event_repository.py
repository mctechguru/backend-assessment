import uuid
from datetime import date
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event, EventType
from app.models.sync_state import SymbolSyncState


class EventRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_event(self, payload: dict[str, Any]) -> tuple[Event, bool]:
        """
        Insert or update one event by (symbol, event_type, event_date).
        Returns (event, created: bool).
        """
        symbol = payload["symbol"]
        event_type = payload["event_type"]
        if isinstance(event_type, EventType):
            pass
        else:
            event_type = EventType(event_type) if isinstance(event_type, str) else event_type
        event_date = payload["event_date"]
        if not isinstance(event_date, date):
            event_date = date.fromisoformat(str(event_date)[:10])
        title = payload["title"]
        details = payload.get("details") or {}

        result = await self._session.execute(
            select(Event).where(
                and_(
                    Event.symbol == symbol,
                    Event.event_type == event_type,
                    Event.event_date == event_date,
                )
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            existing.title = title
            existing.details = details
            await self._session.flush()
            await self._session.refresh(existing)
            return existing, False

        event = Event(
            symbol=symbol,
            event_type=event_type,
            event_date=event_date,
            title=title,
            details=details,
        )
        self._session.add(event)
        await self._session.flush()
        await self._session.refresh(event)
        return event, True

    async def upsert_events_batch(self, payloads: list[dict[str, Any]]) -> tuple[int, int]:
        """Upsert many events. Returns (created_count, updated_count)."""
        created = 0
        updated = 0
        for p in payloads:
            _, is_new = await self.upsert_event(p)
            if is_new:
                created += 1
            else:
                updated += 1
        return created, updated

    async def get_by_id(self, event_id: uuid.UUID) -> Event | None:
        result = await self._session.execute(select(Event).where(Event.id == event_id))
        return result.scalar_one_or_none()

    async def list_events(
        self,
        *,
        symbols: list[str] | None = None,
        event_type: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Event], int]:
        base = select(Event)
        count_stmt = select(func.count()).select_from(Event)

        conditions = []
        if symbols:
            conditions.append(Event.symbol.in_(s.upper() for s in symbols))
        if event_type:
            try:
                et = EventType(event_type)
                conditions.append(Event.event_type == et)
            except ValueError:
                pass
        if from_date:
            conditions.append(Event.event_date >= from_date)
        if to_date:
            conditions.append(Event.event_date <= to_date)

        if conditions:
            base = base.where(and_(*conditions))
            count_stmt = count_stmt.where(and_(*conditions))

        total_result = await self._session.execute(count_stmt)
        total = total_result.scalar() or 0

        base = base.order_by(Event.event_date, Event.symbol).limit(limit).offset(offset)
        result = await self._session.execute(base)
        events = list(result.scalars().all())
        return events, total
