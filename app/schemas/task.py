
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator
)


class TaskCreate(BaseModel):
    machine_id: str = Field(min_length=1, max_length=50)
    start_at: datetime
    stop_at: datetime
    interval_minutes: int = Field(gt=0)

    @field_validator("machine_id")
    @classmethod
    def normalize_machine_id(cls, value: str) -> str:
        value = value.strip().upper()
        if not value:
            raise ValueError("Machine ID cannot be empty")
        return value

    @model_validator(mode="after")
    def validate_schedule(self):
        if self.start_at.tzinfo is None or self.start_at.utcoffset() is None:
            raise ValueError("start_at must include a timezone")

        if self.stop_at.tzinfo is None or self.stop_at.utcoffset() is None:
            raise ValueError("stop_at must include a timezone")

        if self.stop_at <= self.start_at:
            raise ValueError("stop_at must be after start_at")

        return self


class TaskResponse(BaseModel):
    task_id: int = Field(validation_alias="id")
    machine_id: str
    status: Literal["ACTIVE", "PAUSED", "COMPLETED", "DELETED"]
    start_at: datetime
    stop_at: datetime
    interval_minutes: int
    last_processed_cursor: int

    model_config = {
        "from_attributes": True,
        "populate_by_name": True
    }
