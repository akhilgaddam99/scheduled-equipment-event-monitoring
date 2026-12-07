
from datetime import datetime, timezone, timedelta

import pytest

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.task import Task
from app.models.event import Event
from app.models.event_code import EventCode
from app.models.execution import Execution

from app.workers import processing


@pytest.fixture
def worker_db(monkeypatch):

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
        processing,
        "SessionLocal",
        TestSessionLocal
    )

    db = TestSessionLocal()

    now = datetime.now(timezone.utc)

    task = Task(
        machine_id="ETCH-001",
        status="ACTIVE",
        start_at=now - timedelta(minutes=10),
        stop_at=now + timedelta(hours=1),
        interval_minutes=5,
        next_run_at=now,
        last_processed_cursor=0
    )

    rule = EventCode(
        event_code="TEMP_HIGH",
        event_description="High temperature",
        severity="WARNING",
        is_active=True
    )

    db.add_all([task, rule])
    db.commit()
    db.refresh(task)

    task_id = task.id

    db.close()

    yield TestSessionLocal, task_id

    engine.dispose()


class FakeResponse:

    def __init__(
        self,
        status_code=200,
        json_data=None,
        text=""
    ):
        self.status_code = status_code
        self.json_data = json_data
        self.text = text

    def json(self):
        return self.json_data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(
                f"HTTP error: {self.status_code}"
            )


def mock_metadata_response():

    return FakeResponse(
        status_code=200,
        json_data={
            "machine_id": "ETCH-001",
            "file_name": "ETCH-001_1_2.csv",
            "start_cursor": 1,
            "end_cursor": 2,
            "download_url": "/v1/simulator/files/ETCH-001_1_2.csv"
        }
    )


def mock_csv_response():

    return FakeResponse(
        status_code=200,
        text=(
            "cursor,timestamp,event_code\n"
            "1,2026-12-07T10:00:00Z,TEMP_HIGH\n"
            "2,2026-12-07T10:01:00Z,UNKNOWN_EVENT\n"
        )
    )


def test_successful_processing_advances_cursor(
    worker_db,
    monkeypatch
):

    TestSessionLocal, task_id = worker_db

    monkeypatch.setattr(
        processing.httpx,
        "post",
        lambda *args, **kwargs: mock_metadata_response()
    )

    monkeypatch.setattr(
        processing.httpx,
        "get",
        lambda *args, **kwargs: mock_csv_response()
    )

    result = processing.process_equipment_task(task_id)

    assert result["status"] == "SUCCESS"
    assert result["records_downloaded"] == 2
    assert result["matching_events_stored"] == 1

    db = TestSessionLocal()

    task = db.get(Task, task_id)

    assert task.last_processed_cursor == 2

    events = db.scalars(select(Event)).all()

    assert len(events) == 1
    assert events[0].event_code == "TEMP_HIGH"
    assert events[0].severity == "WARNING"

    execution = db.scalars(select(Execution)).first()

    assert execution.status == "SUCCESS"
    assert execution.records_downloaded == 2
    assert execution.matching_events_stored == 1

    db.close()


def test_unregistered_event_is_not_stored(
    worker_db,
    monkeypatch
):

    TestSessionLocal, task_id = worker_db

    monkeypatch.setattr(
        processing.httpx,
        "post",
        lambda *args, **kwargs: mock_metadata_response()
    )

    monkeypatch.setattr(
        processing.httpx,
        "get",
        lambda *args, **kwargs: mock_csv_response()
    )

    result = processing.process_equipment_task(task_id)

    db = TestSessionLocal()

    events = db.scalars(select(Event)).all()

    assert result["records_downloaded"] == 2
    assert len(events) == 1
    assert events[0].event_code == "TEMP_HIGH"

    db.close()


def test_no_new_data_creates_skipped_execution(
    worker_db,
    monkeypatch
):

    TestSessionLocal, task_id = worker_db

    monkeypatch.setattr(
        processing.httpx,
        "post",
        lambda *args, **kwargs: FakeResponse(
            status_code=204
        )
    )

    result = processing.process_equipment_task(task_id)

    assert result["status"] == "SKIPPED"

    db = TestSessionLocal()

    execution = db.scalars(select(Execution)).first()

    assert execution.status == "SKIPPED"
    assert execution.finished_at is not None

    task = db.get(Task, task_id)

    assert task.last_processed_cursor == 0

    db.close()


def test_malformed_csv_does_not_advance_cursor(
    worker_db,
    monkeypatch
):

    TestSessionLocal, task_id = worker_db

    monkeypatch.setattr(
        processing.httpx,
        "post",
        lambda *args, **kwargs: mock_metadata_response()
    )

    monkeypatch.setattr(
        processing.httpx,
        "get",
        lambda *args, **kwargs: FakeResponse(
            status_code=200,
            text="wrong_header,wrong_column\n1,2"
        )
    )

    with pytest.raises(
        ValueError,
        match="Invalid CSV headers"
    ):
        processing.process_equipment_task(task_id)

    db = TestSessionLocal()

    task = db.get(Task, task_id)

    assert task.last_processed_cursor == 0

    execution = db.scalars(select(Execution)).first()

    assert execution.status == "FAILED"
    assert "Invalid CSV headers" in execution.error_message

    db.close()


def test_http_failure_does_not_advance_cursor(
    worker_db,
    monkeypatch
):

    TestSessionLocal, task_id = worker_db

    def failed_download(*args, **kwargs):
        raise RuntimeError("Simulator unavailable")

    monkeypatch.setattr(
        processing.httpx,
        "post",
        failed_download
    )

    with pytest.raises(
        RuntimeError,
        match="Simulator unavailable"
    ):
        processing.process_equipment_task(task_id)

    db = TestSessionLocal()

    task = db.get(Task, task_id)

    assert task.last_processed_cursor == 0

    execution = db.scalars(select(Execution)).first()

    assert execution.status == "FAILED"
    assert execution.error_message == "Simulator unavailable"

    db.close()


def test_paused_task_is_skipped(worker_db):

    TestSessionLocal, task_id = worker_db

    db = TestSessionLocal()

    task = db.get(Task, task_id)
    task.status = "PAUSED"
    db.commit()
    db.close()

    result = processing.process_equipment_task(task_id)

    assert result["status"] == "SKIPPED"


def test_deleted_task_is_skipped(worker_db):

    TestSessionLocal, task_id = worker_db

    db = TestSessionLocal()

    task = db.get(Task, task_id)
    task.status = "DELETED"
    db.commit()
    db.close()

    result = processing.process_equipment_task(task_id)

    assert result["status"] == "SKIPPED"

