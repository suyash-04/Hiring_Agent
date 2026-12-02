import os
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Configure isolated test environment before importing app modules
os.environ["APP_ENV"] = "test"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["EMBEDDING_PROVIDER"] = "mock"
os.environ["TASK_BACKEND"] = "inline"
os.environ["EMAIL_PROVIDER"] = "console"
os.environ["STORAGE_BACKEND"] = "local"

from backend.app.db.models import Base  # noqa: E402
from backend.app.db.session import get_db  # noqa: E402
from backend.app.main import create_app  # noqa: E402
from backend.app.workers import tasks as worker_tasks  # noqa: E402


@pytest_asyncio.fixture
async def test_session_factory(tmp_path: pytest.TempPathFactory) -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    db_file = tmp_path / "test_hiring.db"  # type: ignore[operator]
    os.environ["LOCAL_STORAGE_DIR"] = str(tmp_path / "uploads")  # type: ignore[operator]
    eng = create_async_engine(f"sqlite+aiosqlite:///{db_file}", future=True)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await eng.dispose()


@pytest_asyncio.fixture
async def client(
    test_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncGenerator[AsyncClient, None]:
    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(worker_tasks, "AsyncSessionLocal", test_session_factory)
    # Also patch AsyncSessionLocal inside candidates router
    from backend.app.api.v1 import candidates as cand_router

    monkeypatch.setattr(cand_router, "AsyncSessionLocal", test_session_factory)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
