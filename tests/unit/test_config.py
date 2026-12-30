from __future__ import annotations

import pytest
from pydantic import SecretStr

from chatbot_langgraph.config import Settings


def test_settings_defaults() -> None:
    settings = Settings(_env_file=None, groq_api_key=None)
    assert settings.llm_model == "openai/gpt-oss-120b"
    assert settings.llm_temperature == 0.7
    assert settings.llm_timeout_seconds == 60.0
    assert settings.llm_max_retries == 2
    assert settings.sqlite_db_name == "chatbot.db"


def test_require_groq_api_key_raises_when_missing() -> None:
    settings = Settings(_env_file=None, groq_api_key=None)
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        settings.require_groq_api_key()


def test_require_groq_api_key_raises_when_blank() -> None:
    settings = Settings(_env_file=None, groq_api_key=SecretStr("   "))
    with pytest.raises(ValueError, match="empty"):
        settings.require_groq_api_key()


def test_require_groq_api_key_returns_stripped_value() -> None:
    settings = Settings(_env_file=None, groq_api_key=SecretStr("  test-key  "))
    assert settings.require_groq_api_key() == "test-key"
    assert "test-key" not in repr(settings)
