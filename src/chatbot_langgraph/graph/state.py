from __future__ import annotations

from typing import Annotated, TypedDict
from uuid import UUID

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class ChatState(TypedDict):
    """Shared state persisted across LangGraph nodes and checkpoints.

    Fields:
        messages: Ordered conversation history. Uses LangGraph's `add_messages`
            reducer so new messages are appended (and matching message IDs are
            updated in place) rather than overwriting prior turns. May contain
            user-provided text; do not store secrets, DB sessions, or raw
            request objects in state.
    """

    messages: Annotated[list[BaseMessage], add_messages]


def normalize_thread_id(thread_id: str | UUID) -> str:
    """Normalize a LangGraph thread identifier into a non-empty string."""
    normalized = str(thread_id).strip()
    if not normalized:
        raise ValueError("thread_id must be a non-empty string.")
    return normalized
