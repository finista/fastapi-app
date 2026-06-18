import asyncio
import logging

from celery import Task
from celery.exceptions import MaxRetriesExceededError

from src.celery_app import celery_app
from src.database import get_session
from src.items.constants import ItemStatus
from src.items.repository import ItemRepository

logger = logging.getLogger(__name__)


async def _process_item(item_id: int) -> str:
    async with get_session() as session:
        repo = ItemRepository(session)
        item = await repo.get_by_id(item_id)
        if not item:
            return f"item {item_id} no longer exists, skipping"
        await repo.update(item, status=ItemStatus.PROCESSING)
        return f"processed item {item_id}"


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def process_item_task(self: Task, item_id: int) -> str:
    """Example async follow-up after an item is created. Swap the body for real work
    (calling an external API, running a heavy computation, etc.).

    Celery workers run plain sync functions with no event loop of their own —
    `asyncio.run()` spins one up for the duration of this call so the async
    session/repository can be reused as-is.
    """
    try:
        return asyncio.run(_process_item(item_id))
    except Exception as exc:
        try:
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            logger.exception("process_item_task exhausted retries for item %s", item_id)
            raise


async def _cleanup_archived_items() -> int:
    async with get_session() as session:
        repo = ItemRepository(session)
        rows, _ = await repo.list_paginated(page=1, per_page=1000)
        archived = [row for row in rows if row.status == ItemStatus.ARCHIVED]
        for row in archived:
            await repo.delete(row)
        return len(archived)


@celery_app.task
def cleanup_archived_items_task() -> int:
    """Example scheduled (beat) task — see beat_schedule in src/celery_app.py."""
    return asyncio.run(_cleanup_archived_items())
