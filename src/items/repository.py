from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.items.models import Item


class ItemRepository:
    """DB queries only — no business logic. Commit happens at the service/route level."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, item_id: int) -> Item | None:
        return await self.session.scalar(select(Item).where(Item.id == item_id))

    async def get_by_slug(self, slug: str) -> Item | None:
        return await self.session.scalar(select(Item).where(Item.slug == slug))

    async def list_paginated(self, page: int, per_page: int) -> tuple[list[Item], int]:
        base = select(Item)
        total = int(
            await self.session.scalar(select(func.count()).select_from(base.subquery())) or 0
        )
        rows = list(
            await self.session.scalars(
                base.order_by(Item.id.desc()).offset((page - 1) * per_page).limit(per_page)
            )
        )
        return rows, total

    async def create(self, **kwargs) -> Item:
        item = Item(**kwargs)
        self.session.add(item)
        await self.session.flush()
        await self.session.refresh(item)
        return item

    async def update(self, item: Item, **kwargs) -> Item:
        for key, value in kwargs.items():
            setattr(item, key, value)
        await self.session.flush()
        await self.session.refresh(item)
        return item

    async def delete(self, item: Item) -> None:
        await self.session.delete(item)
        await self.session.flush()
