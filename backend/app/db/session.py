import os
from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from backend.app.core.config import get_settings


def _ensure_sqlite_dir(database_url: str) -> None:
    if database_url.startswith("sqlite"):
        path_part = database_url.split("///", 1)[-1]
        if path_part and path_part != ":memory:":
            parent = os.path.dirname(os.path.abspath(path_part))
            os.makedirs(parent, exist_ok=True)


def create_engine_from_settings(database_url: str | None = None) -> AsyncEngine:
    settings = get_settings()
    url = database_url or settings.database_url
    _ensure_sqlite_dir(url)
    kwargs: dict[str, object] = {"echo": False, "future": True}
    if url.startswith("postgresql"):
        kwargs["pool_pre_ping"] = True
        kwargs["pool_size"] = 10
        kwargs["max_overflow"] = 20
    return create_async_engine(url, **kwargs)


engine = create_engine_from_settings()
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    from backend.app.db.models import Base

    eng = target_engine or engine
    async with eng.begin() as conn:
        if eng.dialect.name == "postgresql":
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
        if eng.dialect.name == "sqlite":
            cols = {
                row[1]
                for row in (await conn.execute(text("PRAGMA table_info(candidates)"))).fetchall()
            }
            if "interview_guide_json" not in cols:
                await conn.execute(text("ALTER TABLE candidates ADD COLUMN interview_guide_json JSON"))


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
