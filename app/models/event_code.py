
from datetime import datetime

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    Boolean,
    CheckConstraint,
    Index,
    func,
    text
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class EventCode(Base):

    __tablename__ = "event_codes"

    __table_args__ = (
        CheckConstraint(
            "severity IN ('INFO', 'WARNING', 'CRITICAL')",
            name="check_event_severity"
        ),
        Index(
            "uq_active_event_code",
            "event_code",
            unique=True,
            sqlite_where=text("is_active = 1")
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    event_code: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    event_description: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    severity: Mapped[str] = mapped_column(
        String(20),
        default="INFO",
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )
