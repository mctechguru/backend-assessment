from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.event import Base


class SymbolSyncState(Base):
    __tablename__ = "symbol_sync_state"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    last_synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
