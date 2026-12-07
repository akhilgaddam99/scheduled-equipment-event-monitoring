from sqlalchemy.orm import Session

from app.models.event_code import EventCode
from app.schemas.event_code import EventCodeCreate


def create_event_code(db: Session, data: EventCodeCreate):
    existing = db.query(EventCode).filter(
        EventCode.event_code == data.event_code,
        EventCode.is_active == True
    ).first()

    if existing:
        raise ValueError("Event code already exists")

    event_code = EventCode(
        event_code=data.event_code,
        event_description=data.event_description,
        severity=data.severity,
        is_active=True
    )

    db.add(event_code)
    db.commit()
    db.refresh(event_code)

    return event_code


def get_active_event_codes(db: Session):
    return db.query(EventCode).filter(
        EventCode.is_active == True
    ).order_by(EventCode.id).all()


def deactivate_event_code(db: Session, event_code: str):
    event_code = event_code.strip().upper()

    existing = db.query(EventCode).filter(
        EventCode.event_code == event_code,
        EventCode.is_active == True
    ).first()

    if not existing:
        return None

    existing.is_active = False
    db.commit()

    return existing