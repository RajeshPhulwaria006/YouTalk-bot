from __future__ import annotations

from langchain_groq import ChatGroq

from ..config import Settings, get_settings


def build_chat_model(settings: Settings | None = None) -> ChatGroq:
    """Create a configured ChatGroq model without import-time side effects."""
    cfg = settings or get_settings()
    api_key = cfg.require_groq_api_key()
    return ChatGroq(
        model_name=cfg.llm_model,
        temperature=cfg.llm_temperature,
        groq_api_key=api_key,
        request_timeout=cfg.llm_timeout_seconds,
        max_retries=cfg.llm_max_retries,
    )
