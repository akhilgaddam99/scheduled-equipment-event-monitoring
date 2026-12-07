
import csv
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.simulator.config import MACHINES
from app.simulator.service import MachineSimulator


@pytest.fixture
def simulator_instance(tmp_path, monkeypatch):

    # Create an isolated temporary SQLite database.
    database_path = tmp_path / "test_simulator.db"

    test_engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False}
    )

    TestSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False
    )

    # Create tables only in the temporary database.
    Base.metadata.create_all(bind=test_engine)

    # Redirect simulator database operations to the test database.
    monkeypatch.setattr(
        "app.simulator.service.SessionLocal",
        TestSessionLocal
    )

    yield MachineSimulator()

    test_engine.dispose()


def test_machine_simulator_has_two_machines(simulator_instance):

    assert "ETCH-001" in MACHINES
    assert "ETCH-002" in MACHINES


def test_cursor_increases_for_each_machine_event(simulator_instance):

    first_event = simulator_instance.generate_event("ETCH-001")
    second_event = simulator_instance.generate_event("ETCH-001")

    assert first_event["cursor"] == 1
    assert second_event["cursor"] == 2
    assert second_event["cursor"] > first_event["cursor"]


def test_each_machine_has_independent_cursors(simulator_instance):

    event_1 = simulator_instance.generate_event("ETCH-001")
    event_2 = simulator_instance.generate_event("ETCH-002")

    assert event_1["cursor"] == 1
    assert event_2["cursor"] == 1


def test_snapshot_metadata_matches_csv_rows(simulator_instance):

    for _ in range(3):
        simulator_instance.generate_event("ETCH-001")

    metadata = simulator_instance.create_snapshot("ETCH-001", 0)

    assert metadata["start_cursor"] == 1
    assert metadata["end_cursor"] == 3

    csv_content = simulator_instance.get_snapshot(
        metadata["file_name"]
    )

    rows = list(csv.reader(csv_content.decode("utf-8").splitlines()))

    assert len(rows) == 4
    assert rows[0] == ["cursor", "timestamp", "event_code"]


def test_snapshot_does_not_exceed_500_rows(simulator_instance):

    for _ in range(600):
        simulator_instance.generate_event("ETCH-001")

    metadata = simulator_instance.create_snapshot("ETCH-001", 0)

    assert metadata["start_cursor"] == 1
    assert metadata["end_cursor"] == 500

    csv_content = simulator_instance.get_snapshot(
        metadata["file_name"]
    )

    rows = csv.reader(csv_content.decode("utf-8").splitlines())

    assert len(list(rows)) == 501


def test_no_new_events_returns_none(simulator_instance):

    metadata = simulator_instance.create_snapshot("ETCH-001", 0)

    assert metadata is None


def test_unknown_machine_raises_value_error(simulator_instance):

    with pytest.raises(ValueError, match="Unknown machine"):
        simulator_instance.create_snapshot("UNKNOWN-001", 0)


def test_events_persist_across_simulator_instances(simulator_instance):

    event = simulator_instance.generate_event("ETCH-001")

    # Create another simulator instance using the same database.
    restarted_simulator = MachineSimulator()

    next_event = restarted_simulator.generate_event("ETCH-001")

    assert event["cursor"] == 1
    assert next_event["cursor"] == 2
