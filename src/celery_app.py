from celery import Celery
from celery.schedules import crontab

from src.config import settings

celery_app = Celery(
    "fastapi_app",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    # Add every domain's tasks module here so Celery picks up its @celery_app.task defs.
    include=["src.items.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    worker_concurrency=1,
    beat_schedule={
        "items-nightly-cleanup": {
            "task": "src.items.tasks.cleanup_archived_items_task",
            "schedule": crontab(hour=2, minute=0),
        },
    },
)
