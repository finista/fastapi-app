from enum import StrEnum


class ItemStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    ARCHIVED = "archived"
