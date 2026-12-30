from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_psycopg_url(url: str) -> str:
    """Convert a SQLAlchemy PostgreSQL URL into a libpq/psycopg URL."""
    cleaned = url.strip()
    if cleaned.startswith("postgresql+psycopg://"):
        return "postgresql://" + cleaned.removeprefix("postgresql+psycopg://")
    return cleaned


def normalize_sqlalchemy_url(url: str) -> str:
    """Convert a PostgreSQL URL to use SQLAlchemy's psycopg3 dialect."""
    cleaned = url.strip()
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned.removeprefix("postgresql://")
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned.removeprefix("postgres://")
    return cleaned


class Settings(BaseSettings):
    """Typed environment-driven application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        validate_by_name=True,
    )

    groq_api_key: SecretStr | None = Field(
        default=None,
        validation_alias="GROQ_API_KEY",
        description="API key for the Groq LLM provider.",
    )
    llm_model: str = Field(
        default="openai/gpt-oss-120b",
        validation_alias="LLM_MODEL",
        description="Default chat model identifier.",
    )
    llm_temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        validation_alias="LLM_TEMPERATURE",
        description="Sampling temperature for model responses.",
    )
    llm_timeout_seconds: float = Field(
        default=60.0,
        gt=0.0,
        validation_alias="LLM_TIMEOUT_SECONDS",
        description="Timeout in seconds for outbound LLM requests.",
    )
    llm_max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
        validation_alias="LLM_MAX_RETRIES",
        description="Maximum number of retries for transient LLM errors.",
    )
    persistence_backend: Literal["sqlite", "postgres"] = Field(
        default="sqlite",
        validation_alias="PERSISTENCE_BACKEND",
        description="Persistence backend: 'sqlite' (local dev) or 'postgres'.",
    )
    database_url: SecretStr | None = Field(
        default=None,
        validation_alias="DATABASE_URL",
        description="PostgreSQL connection URL (required when PERSISTENCE_BACKEND=postgres).",
    )
    db_pool_min_size: int = Field(
        default=1,
        ge=1,
        le=50,
        validation_alias="DB_POOL_MIN_SIZE",
        description="Minimum connections in the psycopg checkpointer pool.",
    )
    db_pool_max_size: int = Field(
        default=10,
        ge=1,
        le=100,
        validation_alias="DB_POOL_MAX_SIZE",
        description="Maximum connections in the psycopg checkpointer pool.",
    )
    sqlite_db_name: str = Field(
        default="chatbot.db",
        validation_alias="SQLITE_DB_NAME",
        description="SQLite database filename stored under src/database/.",
    )
    app_env: str = Field(
        default="development",
        validation_alias="APP_ENV",
        description="Runtime environment name (e.g. development, test, production).",
    )
    cors_origins: list[str] = Field(
        default=["http://localhost:5173", "http://127.0.0.1:5173"],
        validation_alias="CORS_ORIGINS",
        description="Allowed frontend origins for CORS.",
    )
    max_message_chars: int = Field(
        default=8000,
        ge=1,
        le=100_000,
        validation_alias="MAX_MESSAGE_CHARS",
        description="Maximum allowed length of a single user chat message.",
    )
    rate_limit_requests_per_minute: int = Field(
        default=60,
        ge=0,
        le=10_000,
        validation_alias="RATE_LIMIT_REQUESTS_PER_MINUTE",
        description=(
            "Per-client chat requests allowed per minute (0 disables the "
            "in-memory limiter)."
        ),
    )
    jwt_secret_key: SecretStr | None = Field(
        default=None,
        validation_alias="JWT_SECRET_KEY",
        description="Signing secret for JWT access tokens (min 32 chars in production).",
    )
    jwt_algorithm: str = Field(
        default="HS256",
        validation_alias="JWT_ALGORITHM",
        description="JWT signing algorithm.",
    )
    access_token_expire_minutes: int = Field(
        default=60,
        ge=1,
        le=10_080,
        validation_alias="ACCESS_TOKEN_EXPIRE_MINUTES",
        description="Lifetime of issued JWT access tokens in minutes.",
    )

    def validate_production_cors(self) -> None:
        """Reject wildcard CORS origins when running in production."""
        if self.app_env.lower() == "production" and any(
            origin.strip() == "*" for origin in self.cors_origins
        ):
            raise ValueError(
                "Wildcard CORS_ORIGINS ('*') is not permitted when APP_ENV=production."
            )

    def validate_production_security(self) -> None:
        """Enforce security invariants before serving traffic in production."""
        self.validate_production_cors()
        if self.app_env.lower() == "production":
            secret = (
                self.jwt_secret_key.get_secret_value().strip()
                if self.jwt_secret_key is not None
                else ""
            )
            if len(secret) < 32:
                raise ValueError(
                    "JWT_SECRET_KEY must be set to at least 32 characters when APP_ENV=production."
                )

    def require_groq_api_key(self) -> str:
        """Return the Groq API key string or raise a clear configuration error."""
        if self.groq_api_key is None:
            raise ValueError(
                "GROQ_API_KEY is not configured. Set it in your environment or .env file."
            )
        value = self.groq_api_key.get_secret_value().strip()
        if not value:
            raise ValueError(
                "GROQ_API_KEY is empty. Provide a valid key in your environment or .env file."
            )
        return value

    def require_database_url(self) -> str:
        """Return the raw PostgreSQL URL or raise a clear configuration error."""
        if self.database_url is None:
            raise ValueError(
                "DATABASE_URL is not configured. Set it in your environment or .env file."
            )
        value = self.database_url.get_secret_value().strip()
        if not value:
            raise ValueError(
                "DATABASE_URL is empty. Provide a valid PostgreSQL URL."
            )
        return value

    def psycopg_database_url(self) -> str:
        """Return a psycopg-compatible PostgreSQL connection string."""
        return normalize_psycopg_url(self.require_database_url())

    def sqlalchemy_database_url(self) -> str:
        """Return a SQLAlchemy psycopg3-dialect PostgreSQL connection string."""
        return normalize_sqlalchemy_url(self.require_database_url())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance loaded from environment variables."""
    return Settings()
