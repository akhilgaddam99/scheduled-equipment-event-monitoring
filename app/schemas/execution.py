
from datetime import datetime

from pydantic import BaseModel


class ExecutionResponse(BaseModel):
    id: int
    task_id: int
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    file_name: str | None
    start_cursor: int | None
    end_cursor: int | None
    records_downloaded: int
    matching_events_stored: int
    error_message: str | None

    model_config = {"from_attributes": True}
