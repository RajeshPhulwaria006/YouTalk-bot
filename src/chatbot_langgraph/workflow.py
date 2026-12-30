from __future__ import annotations

from typing import TYPE_CHECKING, Any

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph.state import CompiledStateGraph

from .config import Settings, get_settings
from .db_ops import connect, list_thread_ids
from .graph import (
    DEFAULT_SYSTEM_PROMPT,
    ChatState,
    build_chat_graph,
    build_chat_model,
    get_default_tool_registry,
)

if TYPE_CHECKING:
    chatbot: CompiledStateGraph
    checkpointer: SqliteSaver
    threads: list[str]

__all__ = ["ChatState", "create_sqlite_chatbot", "chatbot", "checkpointer", "threads"]

_default_runtime: tuple[CompiledStateGraph, SqliteSaver, list[str]] | None = None


def create_sqlite_chatbot(
    settings: Settings | None = None,
    *,
    system_prompt: str | None = DEFAULT_SYSTEM_PROMPT,
) -> tuple[CompiledStateGraph, SqliteSaver, list[str]]:
    """Initialize the Groq model, SQLite checkpointer, and compiled graph."""
    cfg = settings or get_settings()
    saver = connect(cfg.sqlite_db_name)
    llm = build_chat_model(cfg)
    compiled = build_chat_graph(
        llm,
        checkpointer=saver,
        system_prompt=system_prompt,
        tool_registry=get_default_tool_registry(),
    )
    thread_ids = list_thread_ids(saver)
    return compiled, saver, thread_ids


def _get_default_runtime() -> tuple[CompiledStateGraph, SqliteSaver, list[str]]:
    global _default_runtime
    if _default_runtime is None:
        _default_runtime = create_sqlite_chatbot()
    return _default_runtime


def __getattr__(name: str) -> Any:
    """Lazy compatibility exports for legacy callers (e.g. Streamlit)."""
    if name == "chatbot":
        return _get_default_runtime()[0]
    if name == "checkpointer":
        return _get_default_runtime()[1]
    if name == "threads":
        return _get_default_runtime()[2]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
