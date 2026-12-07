
from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    UniqueConstraint,
    Index
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Event(Base):

    __tablename__ = "events"

    __table_args__ = (
        UniqueConstraint(
            "machine_id",
            "cursor",
            name="uq_machine_cursor"
        ),
        Index(
            "idx_event_machine_timestamp",
            "machine_id",
            "timestamp"
        ),
        Index(
            "idx_event_code",
            "event_code"
        ),
        Index(
            "idx_event_severity",
            "severity"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    machine_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    cursor: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    event_code: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )
