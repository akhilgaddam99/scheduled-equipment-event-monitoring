
from datetime import datetime

from pydantic import BaseModel


class EventResponse(BaseModel):
    id: int
    machine_id: str
    cursor: int
    timestamp: datetime
    event_code: str
    severity: str

    model_config = {"from_attributes": True}


class EventListResponse(BaseModel):
    total_count: int
    page: int
    page_size: int
    events: list[EventResponse]
