from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Strict PostgreSQL mode: non-PostgreSQL DATABASE_URL values are rejected.
    """

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "TadbeerIQ"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = (
        "postgresql+psycopg2://analytiq:change_me_strong_password@localhost:5432/analytiq"
    )
    # Direct (non-pooled) PostgreSQL URL recommended for Alembic DDL migrations on Neon.
    DATABASE_URL_UNPOOLED: str | None = None

    SECRET_KEY: str = "dev_only_replace_this_secret_key_with_32_plus_chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # Optional AI enhancement for NL Analytics Assistant (key-free SQL mode when unset)
    # Gemini is preferred if GEMINI_API_KEY is set; otherwise falls back to OPENAI_API_KEY.
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    OPENAI_API_KEY: str | None = None
    OPENAI_MODEL: str = "gpt-4o-mini"

    UPLOAD_DIR: str = "../data/uploads"
    DEMO_DATA_DIR: str = "../data/demo"
    MAX_UPLOAD_SIZE_MB: int = 100
    ETL_BATCH_SIZE: int = 1000

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_postgres_url(cls, value: str) -> str:
        allowed_prefixes = (
            "postgresql://",
            "postgresql+psycopg2://",
            "postgresql+psycopg://",
            "postgres://",
        )
        if not value or not value.startswith(allowed_prefixes):
            raise ValueError(
                "TadbeerIQ requires a PostgreSQL DATABASE_URL "
                "(starting with postgresql:// or postgresql+psycopg2://). "
                "SQLite and other databases are not supported."
            )
        if value.startswith("postgres://"):
            return "postgresql+psycopg2://" + value[len("postgres://") :]
        return value

    @field_validator("DATABASE_URL_UNPOOLED")
    @classmethod
    def validate_unpooled_postgres_url(cls, value: str | None) -> str | None:
        if not value:
            return None
        return cls.validate_postgres_url(value)

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if len(value) < 16:
            raise ValueError("SECRET_KEY must be at least 16 characters long.")
        return value

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def demo_data_path(self) -> Path:
        path = Path(self.DEMO_DATA_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
