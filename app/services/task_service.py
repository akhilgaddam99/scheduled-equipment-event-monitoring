
from sqlalchemy.orm import Session

from app.models.task import Task
from app.schemas.task import TaskCreate


def create_task(db: Session, data: TaskCreate):
    task = Task(
        machine_id=data.machine_id,
        start_at=data.start_at,
        stop_at=data.stop_at,
        interval_minutes=data.interval_minutes,
        next_run_at=data.start_at,
        status="ACTIVE",
        last_processed_cursor=0
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    return task


def get_tasks(db: Session):
    return db.query(Task).filter(
        Task.status != "DELETED"
    ).order_by(Task.id).all()


def get_task_by_id(db: Session, task_id: int):
    return db.query(Task).filter(
        Task.id == task_id,
        Task.status != "DELETED"
    ).first()


def pause_task(db: Session, task_id: int):
    task = get_task_by_id(db, task_id)

    if not task:
        return None

    if task.status == "ACTIVE":
        task.status = "PAUSED"
        db.commit()
        db.refresh(task)

    return task


def resume_task(db: Session, task_id: int):
    task = get_task_by_id(db, task_id)

    if not task:
        return None

    if task.status == "PAUSED":
        task.status = "ACTIVE"
        db.commit()
        db.refresh(task)

    return task


def delete_task(db: Session, task_id: int):
    task = get_task_by_id(db, task_id)

    if not task:
        return None

    task.status = "DELETED"
    db.commit()

    return task
