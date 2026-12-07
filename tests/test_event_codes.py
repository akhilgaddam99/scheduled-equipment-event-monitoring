
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture
def client():

    # Create an isolated in-memory SQLite database.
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

    # Do not enter the TestClient context manager:
    # this avoids starting the production application lifespan.
    test_client = TestClient(app)

    yield test_client

    app.dependency_overrides.clear()
    test_engine.dispose()


def test_create_event_code(client):

    response = client.post(
        "/v1/event-codes",
        json={"event_code": " temp_high "}
    )

    assert response.status_code == 201
    assert response.json()["event_code"] == "TEMP_HIGH"
    assert response.json()["severity"] == "INFO"
    assert response.json()["is_active"] is True


def test_create_event_code_with_custom_severity(client):

    response = client.post(
        "/v1/event-codes",
        json={
            "event_code": "motor_failure",
            "event_description": "Motor failure detected",
            "severity": "CRITICAL"
        }
    )

    assert response.status_code == 201
    assert response.json()["severity"] == "CRITICAL"


def test_duplicate_event_code_returns_409(client):

    payload = {"event_code": "TEMP_HIGH"}

    first = client.post("/v1/event-codes", json=payload)
    second = client.post("/v1/event-codes", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409


def test_list_only_active_event_codes(client):

    client.post(
        "/v1/event-codes",
        json={"event_code": "TEMP_HIGH"}
    )

    client.post(
        "/v1/event-codes",
        json={"event_code": "MOTOR_FAILURE"}
    )

    response = client.get("/v1/event-codes")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_delete_event_code_soft_deletes(client):

    client.post(
        "/v1/event-codes",
        json={"event_code": "TEMP_HIGH"}
    )

    response = client.delete("/v1/event-codes/TEMP_HIGH")

    assert response.status_code == 204

    listing = client.get("/v1/event-codes")

    assert listing.status_code == 200
    assert listing.json() == []


def test_deleted_event_code_can_be_registered_again(client):

    payload = {"event_code": "TEMP_HIGH"}

    client.post("/v1/event-codes", json=payload)

    delete_response = client.delete(
        "/v1/event-codes/TEMP_HIGH"
    )

    recreate_response = client.post(
        "/v1/event-codes",
        json=payload
    )

    assert delete_response.status_code == 204
    assert recreate_response.status_code == 201


def test_delete_unknown_event_code_returns_404(client):

    response = client.delete(
        "/v1/event-codes/UNKNOWN_CODE"
    )

    assert response.status_code == 404


def test_invalid_severity_returns_422(client):

    response = client.post(
        "/v1/event-codes",
        json={
            "event_code": "TEMP_HIGH",
            "severity": "URGENT"
        }
    )

    assert response.status_code == 422


def test_empty_event_code_returns_422(client):

    response = client.post(
        "/v1/event-codes",
        json={"event_code": "   "}
    )

    assert response.status_code == 422
