from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import Config, settings
from src.database import AsyncSessionLocal


async def get_db_session() -> AsyncGenerator[AsyncSession]:
    """Creates and yields a new async database session, scoped to one request."""
    async with AsyncSessionLocal() as session:
        yield session


def get_settings():
    return settings


SessionDep = Annotated[AsyncSession, Depends(get_db_session)]
SettingsDep = Annotated[Config, Depends(get_settings)]
