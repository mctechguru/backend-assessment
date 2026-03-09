from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_serializer

from app.models.event import EventType

EVENT_TYPE_VALUES = [e.value for e in EventType]


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    symbol: str
    event_type: str | EventType  # earnings | dividend | economic | split
    event_date: date
    title: str
    details: dict = {}
    created_at: datetime

    @field_serializer("event_type")
    def serialize_event_type(self, v: str | EventType) -> str:
        return v.value if isinstance(v, EventType) else v


class EventListResponse(BaseModel):
    data: list[EventResponse]
    total: int
    limit: int
    offset: int
    has_more: bool
