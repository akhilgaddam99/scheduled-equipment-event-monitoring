
from datetime import datetime, timezone, timedelta

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.task import Task
from app.workers import scheduler
from app.workers import processing


@pytest.fixture
def scheduler_db(monkeypatch):

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    TestSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False
    )

    Base.metadata.create_all(bind=engine)

    monkeypatch.setattr(
        scheduler,
        "SessionLocal",
        TestSessionLocal
    )

    db = TestSessionLocal()

    now = datetime.now(timezone.utc)

    task = Task(
        machine_id="ETCH-001",
        status="ACTIVE",
        start_at=now - timedelta(minutes=20),
        stop_at=now + timedelta(hours=1),
        interval_minutes=5,
        next_run_at=now - timedelta(minutes=5),
        last_processed_cursor=0
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    task_id = task.id

    db.close()

    yield TestSessionLocal, task_id

    engine.dispose()


def test_due_task_is_dispatched(
    scheduler_db,
    monkeypatch
):

    TestSessionLocal, task_id = scheduler_db

    dispatched_tasks = []

    monkeypatch.setattr(
        processing.process_equipment_task,
        "delay",
        lambda task_id: dispatched_tasks.append(task_id)
    )

    result = scheduler.dispatch_due_tasks()

    assert result["status"] == "SUCCESS"
    assert result["tasks_dispatched"] == 1
    assert dispatched_tasks == [task_id]


def test_next_run_advances_after_dispatch(
    scheduler_db,
    monkeypatch
):

    TestSessionLocal, task_id = scheduler_db

    monkeypatch.setattr(
        processing.process_equipment_task,
        "delay",
        lambda task_id: None
    )

    scheduler.dispatch_due_tasks()

    db = TestSessionLocal()

    task = db.get(Task, task_id)

    next_run = task.next_run_at

    if next_run.tzinfo is None:
        next_run = next_run.replace(tzinfo=timezone.utc)

    assert next_run > datetime.now(timezone.utc)

    db.close()


def test_future_task_is_not_dispatched(
    scheduler_db,
    monkeypatch
):

    TestSessionLocal, task_id = scheduler_db

    db = TestSessionLocal()

    task = db.get(Task, task_id)
    task.next_run_at = datetime.now(timezone.utc) + timedelta(hours=1)
    db.commit()
    db.close()

    dispatched_tasks = []

    monkeypatch.setattr(
        processing.process_equipment_task,
        "delay",
        lambda task_id: dispatched_tasks.append(task_id)
    )

    result = scheduler.dispatch_due_tasks()

    assert result["tasks_dispatched"] == 0
    assert dispatched_tasks == []


def test_expired_task_is_marked_completed(
    scheduler_db,
    monkeypatch
):

    TestSessionLocal, task_id = scheduler_db

    db = TestSessionLocal()

    task = db.get(Task, task_id)
    task.stop_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    db.close()

    monkeypatch.setattr(
        processing.process_equipment_task,
        "delay",
        lambda task_id: None
    )

    scheduler.dispatch_due_tasks()

    db = TestSessionLocal()

    task = db.get(Task, task_id)

    assert task.status == "COMPLETED"

    db.close()


def test_paused_task_is_not_dispatched(
    scheduler_db,
    monkeypatch
):

    TestSessionLocal, task_id = scheduler_db

    db = TestSessionLocal()

    task = db.get(Task, task_id)
    task.status = "PAUSED"
    db.commit()
    db.close()

    dispatched_tasks = []

    monkeypatch.setattr(
        processing.process_equipment_task,
        "delay",
        lambda task_id: dispatched_tasks.append(task_id)
    )

    result = scheduler.dispatch_due_tasks()

    assert result["tasks_dispatched"] == 0
    assert dispatched_tasks == []
