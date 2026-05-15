from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Always load backend/.env even when cwd is the repo root (uvicorn, scripts, IDE).
_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_ENV_PATH = _BACKEND_ROOT / ".env"

# Field names must NOT be `database_url`: pydantic-settings maps that to env var
# `DATABASE_URL`, which is often set globally (e.g. to localhost:5432) and would
# override this app. These names map to WI_DB_ASYNC / WI_DB_SYNC in the environment.


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = "Workflow Intelligence API"
    secret_key: str = "dev-secret-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cors_origins: str = "http://localhost:3000"

    wi_db_async: str = Field(
        default="postgresql+asyncpg://workflow:workflow@127.0.0.1:5433/workflow_intel",
        description="SQLAlchemy async DSN (asyncpg)",
    )
    wi_db_sync: str = Field(
        default="postgresql+psycopg2://workflow:workflow@127.0.0.1:5433/workflow_intel",
        description="SQLAlchemy sync DSN (psycopg2) for Celery",
    )

    redis_url: str = "redis://localhost:6379/0"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    resend_api_key: str = ""
    email_from: str = "Workflow Intel <onboarding@resend.dev>"

    upload_dir: str = "uploads"
    max_upload_mb: int = 25

    @property
    def database_url(self) -> str:
        return self.wi_db_async

    @property
    def database_url_sync(self) -> str:
        return self.wi_db_sync

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def database_target_log(self) -> str:
        u = urlparse(self.wi_db_async.replace("+asyncpg", ""))
        host = u.hostname or "?"
        port = u.port or 5432
        db = (u.path or "").lstrip("/") or "?"
        return f"{host}:{port}/{db}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
