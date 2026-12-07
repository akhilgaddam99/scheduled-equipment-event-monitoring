
from datetime import datetime, timezone, timedelta

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models.event import Event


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

    yield test_client, TestingSessionLocal

    app.dependency_overrides.clear()
    test_engine.dispose()


def seed_events(TestingSessionLocal):

    db = TestingSessionLocal()

    base_time = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)

    events = [
        Event(
            machine_id="ETCH-001",
            cursor=1,
            timestamp=base_time,
            event_code="TEMP_HIGH",
            severity="WARNING"
        ),
        Event(
            machine_id="ETCH-001",
            cursor=2,
            timestamp=base_time + timedelta(minutes=5),
            event_code="MOTOR_FAILURE",
            severity="CRITICAL"
        ),
        Event(
            machine_id="ETCH-002",
            cursor=1,
            timestamp=base_time + timedelta(minutes=10),
            event_code="TEMP_HIGH",
            severity="INFO"
        ),
        Event(
            machine_id="ETCH-002",
            cursor=2,
            timestamp=base_time + timedelta(minutes=15),
            event_code="PRESSURE_LOW",
            severity="WARNING"
        ),
        Event(
            machine_id="ETCH-001",
            cursor=3,
            timestamp=base_time + timedelta(minutes=20),
            event_code="TEMP_HIGH",
            severity="CRITICAL"
        )
    ]

    db.add_all(events)
    db.commit()
    db.close()


def test_list_all_events(client):

    test_client, TestingSessionLocal = client
    seed_events(TestingSessionLocal)

    response = test_client.get("/v1/events")

    assert response.status_code == 200
    assert response.json()["total_count"] == 5
    assert len(response.json()["events"]) == 5


def test_filter_events_by_machine_id(client):

    test_client, TestingSessionLocal = client
    seed_events(TestingSessionLocal)

    response = test_client.get(
        "/v1/events",
        params={"machine_id": "etch-001"}
    )

    assert response.status_code == 200
    assert response.json()["total_count"] == 3

    assert all(
        event["machine_id"] == "ETCH-001"
        for event in response.json()["events"]
    )


def test_filter_events_by_event_code(client):

    test_client, TestingSessionLocal = client
    seed_events(TestingSessionLocal)

    response = test_client.get(
        "/v1/events",
        params={"event_code": "temp_high"}
    )

    assert response.status_code == 200
    assert response.json()["total_count"] == 3

    assert all(
        event["event_code"] == "TEMP_HIGH"
        for event in response.json()["events"]
    )


def test_filter_events_by_severity(client):

    test_client, TestingSessionLocal = client
    seed_events(TestingSessionLocal)

    response = test_client.get(
        "/v1/events",
        params={"severity": "CRITICAL"}
    )

    assert response.status_code == 200
    assert response.json()["total_count"] == 2

    assert all(
        event["severity"] == "CRITICAL"
        for event in response.json()["events"]
    )


def test_filter_events_by_time_range(client):

    test_client, TestingSessionLocal = client
    seed_events(TestingSessionLocal)

    response = test_client.get(
        "/v1/events",
        params={
            "start_time": "2026-12-07T10:05:00Z",
            "end_time": "2026-12-07T10:15:00Z"
        }
    )

    assert response.status_code == 200
    assert response.json()["total_count"] == 3


def test_time_range_includes_boundary_events(client):

    test_client, TestingSessionLocal = client
    seed_events(TestingSessionLocal)

    response = test_client.get(
        "/v1/events",
        params={
            "start_time": "2026-12-07T10:05:00Z",
            "end_time": "2026-12-07T10:05:00Z"
        }
    )

    assert response.status_code == 200
    assert response.json()["total_count"] == 1
    assert response.json()["events"][0]["event_code"] == "MOTOR_FAILURE"


def test_invalid_time_range_returns_422(client):

    test_client, TestingSessionLocal = client

    response = test_client.get(
        "/v1/events",
        params={
            "start_time": "2026-12-07T12:00:00Z",
            "end_time": "2026-12-07T10:00:00Z"
        }
    )

    assert response.status_code == 422


def test_start_time_requires_timezone(client):

    test_client, TestingSessionLocal = client

    response = test_client.get(
        "/v1/events",
        params={"start_time": "2026-12-07T10:00:00"}
    )

    assert response.status_code == 422


def test_pagination_returns_correct_page(client):

    test_client, TestingSessionLocal = client
    seed_events(TestingSessionLocal)

    response = test_client.get(
        "/v1/events",
        params={"page": 2, "page_size": 2}
    )

    data = response.json()

    assert response.status_code == 200
    assert data["total_count"] == 5
    assert data["page"] == 2
    assert data["page_size"] == 2
    assert len(data["events"]) == 2


def test_events_are_sorted_newest_first(client):

    test_client, TestingSessionLocal = client
    seed_events(TestingSessionLocal)

    response = test_client.get("/v1/events")

    events = response.json()["events"]

    timestamps = [
        event["timestamp"]
        for event in events
    ]

    assert timestamps == sorted(timestamps, reverse=True)


def test_page_size_cannot_exceed_100(client):

    test_client, TestingSessionLocal = client

    response = test_client.get(
        "/v1/events",
        params={"page_size": 101}
    )

    assert response.status_code == 422


def test_page_number_must_be_positive(client):

    test_client, TestingSessionLocal = client

    response = test_client.get(
        "/v1/events",
        params={"page": 0}
    )

    assert response.status_code == 422
