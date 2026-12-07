
import os
from celery import Celery

SIMULATOR_BASE_URL = os.getenv(
    "SIMULATOR_BASE_URL",
    "http://127.0.0.1:8000"
)

REDIS_URL = os.getenv(
    "REDIS_URL",
    "redis://localhost:6379/0"
)

celery_app = Celery(
    "equipment_monitoring",
    broker=REDIS_URL,
    backend=REDIS_URL
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,

    beat_schedule={
        "dispatch-due-equipment-tasks": {
            "task": "app.workers.scheduler.dispatch_due_tasks",
            "schedule": 10.0,
        },
    },
)

celery_app.conf.imports = (
    "app.workers.processing",
    "app.workers.scheduler",
)
