from datetime import datetime, timedelta, timezone
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.models.sync_state import SymbolSyncState


class SyncStateRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_symbols_synced_within_minutes(self, symbols: Sequence[str], minutes: int = 60) -> set[str]:
        """Return symbols that have been synced within the last `minutes`."""
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        result = await self._session.execute(
            select(SymbolSyncState.symbol).where(
                SymbolSyncState.symbol.in_(s.upper() for s in symbols),
                SymbolSyncState.last_synced_at >= cutoff,
            )
        )
        return {row[0] for row in result.all()}

    async def mark_synced(self, symbols: list[str]) -> None:
        """Set last_synced_at to now for each symbol (upsert)."""
        now = datetime.now(timezone.utc)
        for symbol in symbols:
            stmt = pg_insert(SymbolSyncState).values(
                symbol=symbol.upper(),
                last_synced_at=now,
            ).on_conflict_do_update(
                index_elements=["symbol"],
                set_={"last_synced_at": now},
            )
            await self._session.execute(stmt)
        await self._session.flush()
