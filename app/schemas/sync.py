from pydantic import BaseModel


class SyncRequest(BaseModel):
    symbols: list[str]
    force: bool = False


class SyncResponse(BaseModel):
    status: str  # completed | partial | failed
    symbols_synced: list[str]
    symbols_skipped: list[str]
    events_created: int
    events_updated: int
    errors: list[str]
