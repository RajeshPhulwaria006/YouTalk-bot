from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph

from ..stream import EVENT_DONE, EVENT_ERROR, EVENT_TOKEN
from .conversation_service import ConversationService

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ChatResult:
    """Result returned by a non-streaming chat turn."""

    conversation_id: UUID
    content: str


class ChatService:
    """Application use cases for invoking and streaming chat turns."""

    def __init__(
        self,
        graph: CompiledStateGraph,
        conversation_service: ConversationService,
    ) -> None:
        self._graph = graph
        self._conversation_service = conversation_service

    def invoke_chat(
        self, conversation_id: UUID, message: str, *, owner_id: UUID | None = None
    ) -> ChatResult:
        """Execute a single chat turn and return the final assistant text."""
        record = self._conversation_service.get_conversation(
            conversation_id, owner_id=owner_id
        )
        config = {"configurable": {"thread_id": record.thread_id}}
        result = self._graph.invoke(
            {"messages": [HumanMessage(content=message)]},
            config=config,
        )
        self._conversation_service.touch_conversation(record.id)

        raw_messages = result.get("messages", [])
        ai_message = next(
            (m for m in reversed(raw_messages) if isinstance(m, AIMessage)),
            None,
        )
        content = str(ai_message.content) if ai_message and ai_message.content else ""
        return ChatResult(conversation_id=record.id, content=content)

    def stream_chat(
        self, conversation_id: UUID, message: str, *, owner_id: UUID | None = None
    ) -> Iterator[tuple[str, dict[str, Any]]]:
        """Yield structured SSE `(event, payload)` pairs for a chat turn.

        Never exposes internal exception text, stack traces, or secrets.
        """
        record = self._conversation_service.get_conversation(
            conversation_id, owner_id=owner_id
        )
        config = {"configurable": {"thread_id": record.thread_id}}
        chunks: list[str] = []

        try:
            for message_chunk, _metadata in self._graph.stream(
                {"messages": [HumanMessage(content=message)]},
                config=config,
                stream_mode="messages",
            ):
                if isinstance(message_chunk, AIMessage) and message_chunk.content:
                    delta = str(message_chunk.content)
                    chunks.append(delta)
                    yield EVENT_TOKEN, {"delta": delta}
        except Exception:
            logger.exception(
                "Chat stream failed for conversation_id=%s",
                record.id,
            )
            yield EVENT_ERROR, {
                "code": "chat_stream_failed",
                "message": "Unable to generate a response right now. Please try again.",
            }
            return

        self._conversation_service.touch_conversation(record.id)
        yield EVENT_DONE, {
            "conversation_id": str(record.id),
            "content": "".join(chunks),
        }
