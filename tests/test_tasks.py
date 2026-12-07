
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture
def client():

    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False
    )

    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    test_client = TestClient(app)

    yield test_client

    app.dependency_overrides.clear()
    test_engine.dispose()


def valid_task_payload():

    return {
        "machine_id": "ETCH-001",
        "start_at": "2026-12-07T10:00:00Z",
        "stop_at": "2026-12-07T12:00:00Z",
        "interval_minutes": 5
    }


def test_create_task(client):

    response = client.post(
        "/v1/tasks",
        json=valid_task_payload()
    )

    assert response.status_code == 201

    data = response.json()

    assert data["task_id"] == 1
    assert data["machine_id"] == "ETCH-001"
    assert data["status"] == "ACTIVE"
    assert data["interval_minutes"] == 5
    assert data["last_processed_cursor"] == 0


def test_machine_id_is_normalized(client):

    payload = valid_task_payload()
    payload["machine_id"] = " etch-001 "

    response = client.post("/v1/tasks", json=payload)

    assert response.status_code == 201
    assert response.json()["machine_id"] == "ETCH-001"


def test_task_requires_timezone_in_start_at(client):

    payload = valid_task_payload()
    payload["start_at"] = "2026-12-07T10:00:00"

    response = client.post("/v1/tasks", json=payload)

    assert response.status_code == 422


def test_task_requires_timezone_in_stop_at(client):

    payload = valid_task_payload()
    payload["stop_at"] = "2026-12-07T12:00:00"

    response = client.post("/v1/tasks", json=payload)

    assert response.status_code == 422


def test_stop_time_must_be_after_start_time(client):

    payload = valid_task_payload()
    payload["stop_at"] = "2026-12-07T09:00:00Z"

    response = client.post("/v1/tasks", json=payload)

    assert response.status_code == 422


def test_interval_must_be_positive(client):

    payload = valid_task_payload()
    payload["interval_minutes"] = 0

    response = client.post("/v1/tasks", json=payload)

    assert response.status_code == 422


def test_list_tasks(client):

    client.post("/v1/tasks", json=valid_task_payload())

    response = client.get("/v1/tasks")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_task_by_id(client):

    created = client.post(
        "/v1/tasks",
        json=valid_task_payload()
    )

    task_id = created.json()["task_id"]

    response = client.get(f"/v1/tasks/{task_id}")

    assert response.status_code == 200
    assert response.json()["task_id"] == task_id


def test_pause_and_resume_task(client):

    created = client.post(
        "/v1/tasks",
        json=valid_task_payload()
    )

    task_id = created.json()["task_id"]

    pause_response = client.patch(
        f"/v1/tasks/{task_id}/pause"
    )

    assert pause_response.status_code == 200
    assert pause_response.json()["status"] == "PAUSED"

    resume_response = client.patch(
        f"/v1/tasks/{task_id}/resume"
    )

    assert resume_response.status_code == 200
    assert resume_response.json()["status"] == "ACTIVE"


def test_delete_task_soft_deletes(client):

    created = client.post(
        "/v1/tasks",
        json=valid_task_payload()
    )

    task_id = created.json()["task_id"]

    delete_response = client.delete(
        f"/v1/tasks/{task_id}"
    )

    assert delete_response.status_code == 204

    list_response = client.get("/v1/tasks")

    assert list_response.status_code == 200
    assert list_response.json() == []

    get_response = client.get(f"/v1/tasks/{task_id}")

    assert get_response.status_code == 404


def test_unknown_task_returns_404(client):

    response = client.get("/v1/tasks/999")

    assert response.status_code == 404


def test_task_execution_history(client):

    created = client.post(
        "/v1/tasks",
        json=valid_task_payload()
    )

    task_id = created.json()["task_id"]

    response = client.get(
        f"/v1/tasks/{task_id}/executions"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_execution_history_for_unknown_task_returns_404(client):

    response = client.get("/v1/tasks/999/executions")

    assert response.status_code == 404
