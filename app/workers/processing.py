
import csv
import io
from datetime import datetime, timezone

import httpx
from sqlalchemy import select

from app.celery_app import celery_app, SIMULATOR_BASE_URL
from app.database import SessionLocal
from app.models.task import Task
from app.models.event import Event
from app.models.event_code import EventCode
from app.models.execution import Execution


@celery_app.task(
    name="app.workers.processing.process_equipment_task"
)
def process_equipment_task(task_id: int):

    db = SessionLocal()
    execution_id = None

    try:
        task = db.get(Task, task_id)

        if not task or task.status in ("PAUSED", "DELETED", "COMPLETED"):
            return {"status": "SKIPPED", "task_id": task_id}

        now = datetime.now(timezone.utc)

        stop_at = task.stop_at

        # SQLite may return a datetime without timezone information.
        if stop_at.tzinfo is None:
            stop_at = stop_at.replace(tzinfo=timezone.utc)

        if now >= stop_at:
            task.status = "COMPLETED"
            db.commit()
            return {"status": "SKIPPED", "task_id": task_id}

        execution = Execution(
            task_id=task.id,
            status="RUNNING",
            records_downloaded=0,
            matching_events_stored=0
        )

        db.add(execution)
        db.commit()
        db.refresh(execution)
        execution_id = execution.id

        metadata_response = httpx.post(
            f"{SIMULATOR_BASE_URL}/v1/simulator/download",
            json={
                "machine_id": task.machine_id,
                "last_processed_cursor": task.last_processed_cursor
            },
            timeout=30
        )

        if metadata_response.status_code == 204:
            execution.status = "SKIPPED"
            execution.finished_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": "SKIPPED", "task_id": task_id}

        metadata_response.raise_for_status()
        metadata = metadata_response.json()

        file_name = metadata["file_name"]

        execution.file_name = file_name
        execution.start_cursor = metadata["start_cursor"]
        execution.end_cursor = metadata["end_cursor"]

        csv_response = httpx.get(
            f"{SIMULATOR_BASE_URL}/v1/simulator/files/{file_name}",
            timeout=30
        )

        csv_response.raise_for_status()

        reader = csv.DictReader(io.StringIO(csv_response.text))

        if reader.fieldnames != ["cursor", "timestamp", "event_code"]:
            raise ValueError("Invalid CSV headers")

        rows = list(reader)

        parsed_rows = []
        previous_cursor = task.last_processed_cursor

        for row in rows:
            cursor = int(row["cursor"])

            if cursor <= previous_cursor:
                raise ValueError("CSV cursors are not increasing")

            timestamp = datetime.fromisoformat(
                row["timestamp"].replace("Z", "+00:00")
            )

            if timestamp.tzinfo is None:
                raise ValueError("CSV timestamp must include timezone")

            event_code = row["event_code"].strip().upper()

            if not event_code:
                raise ValueError("CSV event code cannot be empty")

            parsed_rows.append({
                "cursor": cursor,
                "timestamp": timestamp,
                "event_code": event_code
            })

            previous_cursor = cursor

        if len(parsed_rows) > 500:
            raise ValueError("CSV exceeds the 500-row limit")

        if not parsed_rows:
            raise ValueError("CSV contains no event rows")

        if parsed_rows[0]["cursor"] != metadata["start_cursor"]:
            raise ValueError("CSV start cursor does not match metadata")

        if parsed_rows[-1]["cursor"] != metadata["end_cursor"]:
            raise ValueError("CSV end cursor does not match metadata")

        execution.records_downloaded = len(parsed_rows)

        active_rules = db.scalars(
            select(EventCode).where(EventCode.is_active.is_(True))
        ).all()

        active_rule_map = {
            rule.event_code: rule.severity
            for rule in active_rules
        }

        matching_count = 0

        for row in parsed_rows:
            severity = active_rule_map.get(row["event_code"])

            if severity is None:
                continue

            existing_event = db.scalar(
                select(Event).where(
                    Event.machine_id == task.machine_id,
                    Event.cursor == row["cursor"]
                )
            )

            if existing_event:
                continue

            db.add(Event(
                machine_id=task.machine_id,
                cursor=row["cursor"],
                timestamp=row["timestamp"],
                event_code=row["event_code"],
                severity=severity
            ))

            matching_count += 1

        task.last_processed_cursor = parsed_rows[-1]["cursor"]

        execution.matching_events_stored = matching_count
        execution.status = "SUCCESS"
        execution.finished_at = datetime.now(timezone.utc)

        db.commit()

        return {
            "status": "SUCCESS",
            "task_id": task_id,
            "records_downloaded": len(parsed_rows),
            "matching_events_stored": matching_count
        }

    except Exception as error:
        db.rollback()

        if execution_id is not None:
            failed_execution = db.get(Execution, execution_id)

            if failed_execution:
                failed_execution.status = "FAILED"
                failed_execution.error_message = str(error)
                failed_execution.finished_at = datetime.now(timezone.utc)
                db.commit()

        raise

    finally:
        db.close()
