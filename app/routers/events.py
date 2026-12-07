
from asyncio import events
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.event import Event
from app.schemas.event import EventListResponse


router = APIRouter(
    prefix="/v1/events",
    tags=["Events"]
)


@router.get("", response_model=EventListResponse)
def list_events(
    machine_id: str | None = None,
    event_code: str | None = None,
    severity: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db)
):

    if start_time and (
        start_time.tzinfo is None or start_time.utcoffset() is None
    ):
        raise HTTPException(
            status_code=422,
            detail="start_time must include a timezone"
        )

    if end_time and (
        end_time.tzinfo is None or end_time.utcoffset() is None
    ):
        raise HTTPException(
            status_code=422,
            detail="end_time must include a timezone"
        )

    if start_time and end_time and start_time > end_time:
        raise HTTPException(
            status_code=422,
            detail="start_time must be before or equal to end_time"
        )

    query = db.query(Event)

    if machine_id:
        query = query.filter(
            Event.machine_id == machine_id.strip().upper()
        )

    if event_code:
        query = query.filter(
            Event.event_code == event_code.strip().upper()
        )

    if severity:
        query = query.filter(
            Event.severity == severity.strip().upper()
        )

    if start_time:
        query = query.filter(Event.timestamp >= start_time)

    if end_time:
        query = query.filter(Event.timestamp <= end_time)

    total_count = query.count()

    events = query.order_by(
        Event.timestamp.desc(),
        Event.id.desc()
    ).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    return {
    "events": events,
    "total_count": total_count,
    "page": page,
    "page_size": page_size
}
