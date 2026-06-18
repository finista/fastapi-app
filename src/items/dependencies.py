from typing import Annotated

from fastapi import Depends

from src.dependencies import SessionDep
from src.items.exceptions import ItemNotFound
from src.items.models import Item
from src.items.repository import ItemRepository


async def get_valid_item(item_id: int, session: SessionDep) -> Item:
    item = await ItemRepository(session).get_by_id(item_id)
    if not item:
        raise ItemNotFound()
    return item


ItemDep = Annotated[Item, Depends(get_valid_item)]
