
import csv
import io
import random
import threading

from datetime import datetime, timezone

from sqlalchemy import func, select

from app.database import SessionLocal
from app.models.simulator import SimulatorEvent, SimulatorSnapshot
from app.models.task import Task

from app.simulator.config import (
    MACHINES,
    EVENT_CODES,
    EVENT_DISTRIBUTION,
    GENERATION_INTERVAL,
    MAX_SNAPSHOT_ROWS
)


class MachineSimulator:

    def __init__(self):
        self.lock = threading.RLock()
        self.generator_thread = None
        self.running = False
        self.stop_event = threading.Event()

    # Generate one persistent event for a machine
    def generate_event(self, machine_id):

        if machine_id not in MACHINES:
            raise ValueError("Unknown machine")

        db = SessionLocal()

        try:
            with self.lock:

                latest_cursor = db.scalar(
                    select(func.max(SimulatorEvent.cursor)).where(
                        SimulatorEvent.machine_id == machine_id
                    )
                ) or 0

                # Preserve the cursor already processed by existing tasks.
                processed_cursor = db.scalar(
                    select(func.max(Task.last_processed_cursor)).where(
                        Task.machine_id == machine_id
                    )
                ) or 0

                cursor = max(latest_cursor, processed_cursor) + 1

                event_code = random.choices(
                    EVENT_CODES,
                    weights=EVENT_DISTRIBUTION,
                    k=1
                )[0]

                event = SimulatorEvent(
                    machine_id=machine_id,
                    cursor=cursor,
                    timestamp=datetime.now(timezone.utc),
                    event_code=event_code
                )

                db.add(event)
                db.commit()
                db.refresh(event)

                return {
                    "cursor": event.cursor,
                    "timestamp": event.timestamp,
                    "event_code": event.event_code
                }

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    # Continuously generate events
    def generate_events(self):

        while not self.stop_event.is_set():

            for machine_id in MACHINES:

                if self.stop_event.is_set():
                    break

                try:
                    self.generate_event(machine_id)
                except Exception as error:
                    print(
                        f"Simulator generation failed for "
                        f"{machine_id}: {error}"
                    )

            self.stop_event.wait(GENERATION_INTERVAL)

    # Start the background generator
    def start(self):

        if (
            self.generator_thread is not None
            and self.generator_thread.is_alive()
        ):
            return

        self.stop_event.clear()
        self.running = True

        self.generator_thread = threading.Thread(
            target=self.generate_events,
            daemon=True
        )

        self.generator_thread.start()

    # Stop the background generator
    def stop(self):

        self.running = False
        self.stop_event.set()

        if self.generator_thread is not None:
            self.generator_thread.join(timeout=5)
            self.generator_thread = None

    # Create a persistent CSV snapshot
    def create_snapshot(
        self,
        machine_id,
        last_processed_cursor
    ):

        if machine_id not in MACHINES:
            raise ValueError("Unknown machine")

        if last_processed_cursor < 0:
            raise ValueError("Cursor cannot be negative")

        db = SessionLocal()

        try:
            with self.lock:

                events = db.scalars(
                    select(SimulatorEvent)
                    .where(
                        SimulatorEvent.machine_id == machine_id,
                        SimulatorEvent.cursor > last_processed_cursor
                    )
                    .order_by(SimulatorEvent.cursor)
                    .limit(MAX_SNAPSHOT_ROWS)
                ).all()

                if not events:
                    return None

                start_cursor = events[0].cursor
                end_cursor = events[-1].cursor

                file_name = (
                    f"{machine_id}_"
                    f"{start_cursor}_"
                    f"{end_cursor}.csv"
                )

                # Return an existing immutable snapshot if available.
                existing_snapshot = db.scalar(
                    select(SimulatorSnapshot).where(
                        SimulatorSnapshot.file_name == file_name
                    )
                )

                if existing_snapshot:
                    return {
                        "machine_id": machine_id,
                        "file_name": file_name,
                        "start_cursor": start_cursor,
                        "end_cursor": end_cursor,
                        "download_url": (
                            f"/v1/simulator/files/{file_name}"
                        )
                    }

                csv_buffer = io.StringIO()
                writer = csv.writer(csv_buffer)

                writer.writerow([
                    "cursor",
                    "timestamp",
                    "event_code"
                ])

                for event in events:
                    timestamp = event.timestamp

                    if timestamp.tzinfo is None:
                        timestamp = timestamp.replace(
                            tzinfo=timezone.utc
                        )

                    writer.writerow([
                        event.cursor,
                        timestamp.isoformat().replace("+00:00", "Z"),
                        event.event_code
                    ])

                csv_content = csv_buffer.getvalue().encode("utf-8")

                snapshot = SimulatorSnapshot(
                    file_name=file_name,
                    machine_id=machine_id,
                    start_cursor=start_cursor,
                    end_cursor=end_cursor,
                    csv_content=csv_content
                )

                db.add(snapshot)
                db.commit()

                return {
                    "machine_id": machine_id,
                    "file_name": file_name,
                    "start_cursor": start_cursor,
                    "end_cursor": end_cursor,
                    "download_url": (
                        f"/v1/simulator/files/{file_name}"
                    )
                }

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    # Retrieve a persistent CSV snapshot
    def get_snapshot(self, file_name):

        db = SessionLocal()

        try:
            snapshot = db.scalar(
                select(SimulatorSnapshot).where(
                    SimulatorSnapshot.file_name == file_name
                )
            )

            if snapshot is None:
                return None

            return snapshot.csv_content

        finally:
            db.close()


# Create one simulator instance
simulator = MachineSimulator()
