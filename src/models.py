# Alembic discovers tables via this file — every ORM model must be imported here.
from src.items.models import Item

__all__ = ["Item"]
