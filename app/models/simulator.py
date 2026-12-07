
from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    LargeBinary,
    UniqueConstraint,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SimulatorEvent(Base):
    __tablename__ = "simulator_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    machine_id: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    cursor: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    event_code: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "machine_id",
            "cursor",
            name="uq_simulator_machine_cursor"
        ),
    )


class SimulatorSnapshot(Base):
    __tablename__ = "simulator_snapshots"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    file_name: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False
    )

    machine_id: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    start_cursor: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    end_cursor: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    csv_content: Mapped[bytes] = mapped_column(
        LargeBinary, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
