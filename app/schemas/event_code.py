from pydantic import BaseModel, Field, field_validator
from typing import Literal


class EventCodeCreate(BaseModel):
    event_code: str = Field(min_length=1, max_length=100)
    event_description: str | None = Field(default=None, max_length=255)
    severity: Literal["INFO", "WARNING", "CRITICAL"] = "INFO"

    @field_validator("event_code")
    @classmethod
    def normalize_event_code(cls, value: str) -> str:
        value = value.strip().upper()

        if not value:
            raise ValueError("Event code cannot be empty")

        return value


class EventCodeResponse(BaseModel):
    id: int
    event_code: str
    event_description: str | None
    severity: str
    is_active: bool

    model_config = {"from_attributes": True}