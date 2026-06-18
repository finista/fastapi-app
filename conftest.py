import os

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("ENVIRONMENT", "DEV")

from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import src.models  # noqa: F401 -- register every ORM model with Base.metadata
from src.database import Base
from src.dependencies import get_db_session
from src.main import app


@pytest.fixture()
async def db_session() -> AsyncGenerator[AsyncSession]:
    """Fresh in-memory SQLite database per test, isolated from every other test.

    StaticPool keeps every checkout on the same connection — without it, each
    new session would see an empty, unrelated `:memory:` database.
    """
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    TestingSessionLocal = async_sessionmaker(engine, expire_on_commit=False)
    async with TestingSessionLocal() as session:
        yield session

    await engine.dispose()


@pytest.fixture()
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient]:
    """Async HTTP client wired to the FastAPI app via ASGITransport.

    Overrides get_db_session so request-scoped DB access hits the in-memory
    database from db_session rather than the real configured database.
    """

    async def _override_db():
        yield db_session

    app.dependency_overrides[get_db_session] = _override_db
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac
    finally:
        app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def _stub_celery_dispatch(monkeypatch: pytest.MonkeyPatch):
    """Routes enqueue background work with task.delay(...). Stub it out so
    HTTP-level tests never need a running Celery worker/broker. Test task
    bodies directly instead (call the task function, not .delay())."""
    monkeypatch.setattr("src.items.service.process_item_task.delay", lambda *a, **k: None)
