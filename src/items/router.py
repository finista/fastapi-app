from fastapi import APIRouter, Query, status

from src.dependencies import SessionDep
from src.items import service
from src.items.dependencies import ItemDep
from src.items.schemas import ItemCreate, ItemListResponse, ItemResponse, ItemUpdate

router = APIRouter(prefix="/items", tags=["Items"])


@router.post(
    "",
    response_model=ItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an item",
)
async def create_item(payload: ItemCreate, session: SessionDep) -> ItemResponse:
    item = await service.create_item(session, payload)
    return ItemResponse.model_validate(item)


@router.get("", response_model=ItemListResponse, summary="List items")
async def list_items(
    session: SessionDep,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=25, ge=1, le=200),
) -> ItemListResponse:
    rows, total = await service.list_items(session, page=page, per_page=per_page)
    return ItemListResponse(
        items=[ItemResponse.model_validate(row) for row in rows],
        page=page,
        per_page=per_page,
        total=total,
        total_pages=max(1, -(-total // per_page)),
    )


@router.get("/{item_id}", response_model=ItemResponse, summary="Get an item")
async def get_item(item: ItemDep) -> ItemResponse:
    return ItemResponse.model_validate(item)


@router.patch("/{item_id}", response_model=ItemResponse, summary="Update an item")
async def update_item(item: ItemDep, payload: ItemUpdate, session: SessionDep) -> ItemResponse:
    updated = await service.update_item(session, item, payload)
    return ItemResponse.model_validate(updated)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an item")
async def delete_item(item: ItemDep, session: SessionDep) -> None:
    await service.delete_item(session, item)
