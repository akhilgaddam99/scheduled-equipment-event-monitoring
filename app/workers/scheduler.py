
from datetime import datetime, timezone, timedelta

from sqlalchemy import update

from app.celery_app import celery_app
from app.database import SessionLocal
from app.models.task import Task


@celery_app.task(name="app.workers.scheduler.dispatch_due_tasks")
def dispatch_due_tasks():

    db = SessionLocal()

    try:
        now = datetime.now(timezone.utc)
        now_naive = now.replace(tzinfo=None)

        tasks = db.query(Task).filter(
            Task.status == "ACTIVE",
            Task.next_run_at.isnot(None)
        ).all()

        dispatched = 0

        for task in tasks:

            next_run = task.next_run_at
            stop_at = task.stop_at

            # SQLite returns timezone-naive datetimes.
            if next_run.tzinfo is None:
                next_run = next_run.replace(tzinfo=timezone.utc)

            if stop_at.tzinfo is None:
                stop_at = stop_at.replace(tzinfo=timezone.utc)

            if now >= stop_at:
                task.status = "COMPLETED"
                db.commit()
                continue

            if now < next_run:
                continue

            # Calculate the next cadence slot.
            interval_seconds = task.interval_minutes * 60

            elapsed_seconds = (now - next_run).total_seconds()

            intervals_passed = (
                int(elapsed_seconds // interval_seconds) + 1
            )

            new_next_run = next_run + timedelta(
                seconds=interval_seconds * intervals_passed
            )

            # Atomically claim this scheduled occurrence.
            result = db.execute(
                update(Task)
                .where(
                    Task.id == task.id,
                    Task.status == "ACTIVE",
                    Task.next_run_at == task.next_run_at
                )
                .values(next_run_at=new_next_run.replace(tzinfo=None))
            )

            if result.rowcount != 1:
                db.rollback()
                continue

            # Save the schedule advancement before dispatching.
            db.commit()

            # Queue the processing task.
            from app.workers.processing import process_equipment_task

            process_equipment_task.delay(task.id)

            dispatched += 1

        return {
            "status": "SUCCESS",
            "tasks_dispatched": dispatched
        }

    finally:
        db.close()
