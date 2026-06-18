from sqlalchemy.ext.asyncio import AsyncSession

from src.items.exceptions import ItemNotFound
from src.items.models import Item
from src.items.repository import ItemRepository
from src.items.schemas import ItemCreate, ItemUpdate
from src.items.tasks import process_item_task
from src.items.utils import slugify


async def create_item(session: AsyncSession, payload: ItemCreate) -> Item:
    repo = ItemRepository(session)
    item = await repo.create(
        name=payload.name,
        slug=slugify(payload.name),
        description=payload.description,
    )
    await session.commit()
    process_item_task.delay(item.id)
    return item


async def get_item(session: AsyncSession, item_id: int) -> Item:
    item = await ItemRepository(session).get_by_id(item_id)
    if not item:
        raise ItemNotFound()
    return item


async def list_items(session: AsyncSession, page: int, per_page: int) -> tuple[list[Item], int]:
    return await ItemRepository(session).list_paginated(page=page, per_page=per_page)


async def update_item(session: AsyncSession, item: Item, payload: ItemUpdate) -> Item:
    changes = payload.model_dump(exclude_unset=True)
    updated = await ItemRepository(session).update(item, **changes)
    await session.commit()
    return updated


async def delete_item(session: AsyncSession, item: Item) -> None:
    await ItemRepository(session).delete(item)
    await session.commit()
