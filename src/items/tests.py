import asyncio

import pytest
from httpx import AsyncClient

from src.database import AsyncSessionLocal, Base, engine
from src.items.constants import ItemStatus
from src.items.models import Item
from src.items.tasks import process_item_task
from src.items.utils import slugify


def test_slugify():
    assert slugify("  Hello, World!  ") == "hello-world"


@pytest.mark.asyncio
async def test_create_item(client: AsyncClient):
    resp = await client.post("/items", json={"name": "First Item"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "First Item"
    assert body["slug"] == "first-item"
    assert body["status"] == "pending"


@pytest.mark.asyncio
async def test_get_item_not_found(client: AsyncClient):
    resp = await client.get("/items/999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_list_items_pagination(client: AsyncClient):
    for i in range(3):
        await client.post("/items", json={"name": f"Item {i}"})

    resp = await client.get("/items", params={"page": 1, "per_page": 2})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert body["total_pages"] == 2


@pytest.mark.asyncio
async def test_update_item(client: AsyncClient):
    created = await client.post("/items", json={"name": "Original"})
    item_id = created.json()["id"]

    resp = await client.patch(f"/items/{item_id}", json={"name": "Renamed", "is_active": False})
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "Renamed"
    assert body["is_active"] is False


@pytest.mark.asyncio
async def test_delete_item(client: AsyncClient):
    created = await client.post("/items", json={"name": "To delete"})
    item_id = created.json()["id"]

    resp = await client.delete(f"/items/{item_id}")
    assert resp.status_code == 204

    resp = await client.get(f"/items/{item_id}")
    assert resp.status_code == 404


def test_process_item_task_marks_processing():
    """Celery tasks aren't exercised through .delay() in HTTP tests (see the
    _stub_celery_dispatch fixture in conftest.py) — call the task function
    directly instead. It's a plain sync function (Celery's contract), so this
    runs outside any event loop, same as a real worker process would call it."""

    async def _setup() -> int:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with AsyncSessionLocal() as session:
            item = Item(name="Demo", slug="demo")
            session.add(item)
            await session.commit()
            return item.id

    async def _get_status(item_id: int) -> ItemStatus:
        async with AsyncSessionLocal() as session:
            item = await session.get(Item, item_id)
            return item.status

    async def _teardown() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)

    item_id = asyncio.run(_setup())
    try:
        result = process_item_task(item_id)
        assert result == f"processed item {item_id}"
        assert asyncio.run(_get_status(item_id)) == ItemStatus.PROCESSING
    finally:
        asyncio.run(_teardown())
