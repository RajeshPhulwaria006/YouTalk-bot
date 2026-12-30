from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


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


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance loaded from environment variables."""
    return Settings()
