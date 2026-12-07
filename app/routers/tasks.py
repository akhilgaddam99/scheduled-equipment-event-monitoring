
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.models.execution import Execution
from app.schemas.execution import ExecutionResponse

from app.database import get_db
from app.schemas.task import TaskCreate, TaskResponse
from app.services.task_service import (
    create_task,
    get_tasks,
    get_task_by_id,
    pause_task,
    resume_task,
    delete_task
)

router = APIRouter(
    prefix="/v1/tasks",
    tags=["Task Scheduling"]
)


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED
)
def create_new_task(
    data: TaskCreate,
    db: Session = Depends(get_db)
):
    return create_task(db, data)


@router.get("", response_model=list[TaskResponse])
def list_all_tasks(db: Session = Depends(get_db)):
    return get_tasks(db)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    db: Session = Depends(get_db)
):
    task = get_task_by_id(db, task_id)

    if not task:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    return task


@router.patch("/{task_id}/pause", response_model=TaskResponse)
def pause_existing_task(
    task_id: int,
    db: Session = Depends(get_db)
):
    task = pause_task(db, task_id)

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return task


@router.patch("/{task_id}/resume", response_model=TaskResponse)
def resume_existing_task(
    task_id: int,
    db: Session = Depends(get_db)
):
    task = resume_task(db, task_id)

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_existing_task(
    task_id: int,
    db: Session = Depends(get_db)
):
    task = delete_task(db, task_id)

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return None


@router.get(
    "/{task_id}/executions",
    response_model=list[ExecutionResponse]
)
def get_task_executions(
    task_id: int,
    db: Session = Depends(get_db)
):
    task = get_task_by_id(db, task_id)

    if not task:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    executions = db.query(Execution).filter(
        Execution.task_id == task_id
    ).order_by(
        Execution.started_at.desc(),
        Execution.id.desc()
    ).all()

    return executions