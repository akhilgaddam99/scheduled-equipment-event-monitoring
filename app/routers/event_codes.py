
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.event_code import EventCodeCreate, EventCodeResponse
from app.services.event_code_service import (
    create_event_code,
    get_active_event_codes,
    deactivate_event_code
)

router = APIRouter(
    prefix="/v1/event-codes",
    tags=["Event Code Rules"]
)


@router.post(
    "",
    response_model=EventCodeResponse,
    status_code=status.HTTP_201_CREATED
)
def create_rule(
    data: EventCodeCreate,
    db: Session = Depends(get_db)
):
    try:
        return create_event_code(db, data)
    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        )


@router.get("", response_model=list[EventCodeResponse])
def list_rules(db: Session = Depends(get_db)):
    return get_active_event_codes(db)


@router.delete("/{event_code}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(
    event_code: str,
    db: Session = Depends(get_db)
):
    result = deactivate_event_code(db, event_code)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Event code not found"
        )

    return None
