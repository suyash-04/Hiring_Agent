from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from backend.app.api.v1 import auth, candidates, interviews, jobs, outbox, public, telemetry
from backend.app.core.config import get_settings
from backend.app.core.logging import configure_logging, get_logger
from backend.app.core.security import hash_password
from backend.app.db.models import User
from backend.app.db.session import AsyncSessionLocal, init_db

logger = get_logger(__name__)


async def _seed_dev_admin() -> None:
    settings = get_settings()
    if settings.app_env not in ("development", "test"):
        return
    async with AsyncSessionLocal() as db:
        existing = (
            await db.execute(select(User).where(User.email == settings.dev_admin_email.lower()))
        ).scalar_one_or_none()
        if not existing:
            db.add(
                User(
                    email=settings.dev_admin_email.lower(),
                    full_name="Lead Technical Recruiter",
                    hashed_password=hash_password(settings.dev_admin_password),
                    role="admin",
                )
            )
            await db.commit()
            logger.info("dev_admin_seeded", email=settings.dev_admin_email)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    configure_logging(
        app_name=settings.app_name,
        json_logs=(settings.app_env == "production"),
    )
    await init_db()
    await _seed_dev_admin()
    logger.info("application_started", env=settings.app_env, llm_provider=settings.llm_provider)
    yield
    logger.info("application_shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {
            "status": "ok",
            "env": settings.app_env,
            "llm_provider": settings.llm_provider,
        }

    api_prefix = "/api/v1"
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(jobs.router, prefix=api_prefix)
    app.include_router(candidates.router, prefix=api_prefix)
    app.include_router(outbox.router, prefix=api_prefix)
    app.include_router(interviews.router, prefix=api_prefix)
    app.include_router(telemetry.router, prefix=api_prefix)
    app.include_router(public.router, prefix=api_prefix)

    return app


app = create_app()
