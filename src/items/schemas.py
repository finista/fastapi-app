from datetime import datetime

from pydantic import BaseModel, Field

from src.items.constants import ItemStatus


class ItemCreate(BaseModel):
    name: str = Field(min_length=1, max_length=256)
    description: str = Field(default="", max_length=4000)


class ItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=256)
    description: str | None = Field(default=None, max_length=4000)
    is_active: bool | None = None
    status: ItemStatus | None = None


class ItemResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: str
    is_active: bool
    status: ItemStatus
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ItemListResponse(BaseModel):
    items: list[ItemResponse]
    page: int
    per_page: int
    total: int
    total_pages: int
