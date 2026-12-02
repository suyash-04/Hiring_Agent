from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import AliasChoices, Field, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_name: str = "Hiring AI Platform"
    secret_key: str = Field(
        default="dev-only-secret-key-please-override-in-production-32chars",
        min_length=16,
    )
    access_token_expire_minutes: int = 60 * 24
    allowed_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"
    public_app_url: str = "http://localhost:5173"

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/hiring_platform.db"

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        """Normalize Neon/Render postgres URLs for SQLAlchemy asyncpg automatically."""
        if not isinstance(value, str):
            return value
        url = value.strip()
        if url.startswith("postgres://"):
            url = "postgresql+asyncpg://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+asyncpg://" + url[len("postgresql://") :]

        if url.startswith("postgresql+asyncpg://"):
            parts = urlsplit(url)
            params = []
            for k, v in parse_qsl(parts.query, keep_blank_values=True):
                if k == "channel_binding":
                    continue
                if k == "sslmode":
                    params.append(("ssl", v))
                else:
                    params.append((k, v))
            url = urlunsplit(parts._replace(query=urlencode(params)))
        return url

    # Background Tasks & PubSub
    task_backend: Literal["inline", "arq"] = "inline"
    redis_url: str = "redis://localhost:6379/0"

    # Storage
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_dir: str = "./data/uploads"
    s3_endpoint_url: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_bucket: str = "hiring-resumes"
    s3_region: str = "us-east-1"
    max_resume_bytes: int = 10 * 1024 * 1024  # 10 MB

    # LLM & Embeddings Gateway
    llm_provider: Literal["mock", "gemini", "openai", "anthropic", "ollama"] = "mock"
    llm_model: str = "gemini-3.5-flash-lite"
    embedding_provider: Literal["mock", "gemini", "openai", "ollama"] = "mock"
    embedding_model: str = "gemini-embedding-001"
    llm_max_concurrency: int = 4
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    ollama_base_url: str = "http://localhost:11434"

    # Email Provider
    email_provider: Literal["console", "smtp", "resend", "gmail_api"] = "console"
    email_from: str = "recruiting@hiringai.dev"
    gmail_token_file: str = "token.json"
    gmail_token_json: str | None = None
    gmail_credentials_file: str = "gmailcredentials.json"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    resend_api_key: str | None = None

    # Optional Integrations
    facebook_page_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("FACEBOOK_PAGE_ID", "PAGE_ID"),
    )
    facebook_page_token: str | None = Field(
        default=None,
        validation_alias=AliasChoices("FACEBOOK_PAGE_TOKEN", "PAGE_TOKEN"),
    )
    webhook_job_post_url: str | None = None

    # Optional Observability
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str = Field(
        default="https://cloud.langfuse.com",
        validation_alias=AliasChoices("LANGFUSE_HOST", "LANGFUSE_BASE_URL"),
    )

    # Dev seed
    dev_admin_email: str = "recruiter@hiringai.dev"
    dev_admin_password: str = "changeme123"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")


@lru_cache
def get_settings() -> Settings:
    return Settings()
