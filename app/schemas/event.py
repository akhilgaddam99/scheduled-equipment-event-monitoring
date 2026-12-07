
from datetime import datetime

from pydantic import BaseModel, Field


class EventResponse(BaseModel):
    event_id: int = Field(validation_alias="id")
    machine_id: str
    cursor: int
    timestamp: datetime
    event_code: str
    severity: str

    model_config = {"from_attributes": True}


class EventListResponse(BaseModel):
    events: list[EventResponse]
    total_count: int
    page: int
    page_size: int
