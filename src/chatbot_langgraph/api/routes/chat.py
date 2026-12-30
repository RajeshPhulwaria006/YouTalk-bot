from __future__ import annotations

import logging
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from ...auth import UserRecord
from ...config import Settings
from ...services import ChatService, ConversationNotFoundError, ConversationService
from ...stream import SSE_HEADERS, format_sse_event
from ..dependencies import (
    get_app_settings,
    get_chat_service,
    get_conversation_service,
    get_current_user,
)
from ..schemas import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


def _validate_message_size(message: str, settings: Settings) -> None:
    if len(message) > settings.max_message_chars:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Message exceeds maximum length of {settings.max_message_chars} characters.",
        )


@router.post("", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    current_user: UserRecord = Depends(get_current_user),
    settings: Settings = Depends(get_app_settings),
    chat_service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    """Non-streaming chat endpoint scoped to the authenticated user."""
    _validate_message_size(payload.message, settings)
    try:
        result = chat_service.invoke_chat(
            payload.conversation_id, payload.message, owner_id=current_user.id
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        ) from exc
    except Exception as exc:
        logger.exception(
            "Chat invocation failed for conversation_id=%s", payload.conversation_id
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to generate a response right now. Please try again.",
        ) from exc
    return ChatResponse(conversation_id=result.conversation_id, content=result.content)


@router.post("/stream")
def chat_stream(
    payload: ChatRequest,
    current_user: UserRecord = Depends(get_current_user),
    settings: Settings = Depends(get_app_settings),
    conversation_service: ConversationService = Depends(get_conversation_service),
    chat_service: ChatService = Depends(get_chat_service),
) -> StreamingResponse:
    """Stream assistant tokens over Server-Sent Events (SSE).

    Events:
      - ``token``: ``{"delta": "<text>"}``
      - ``done``: ``{"conversation_id": "<uuid>", "content": "<full text>"}``
      - ``error``: ``{"code": "<code>", "message": "<safe message>"}``
    """
    _validate_message_size(payload.message, settings)
    try:
        conversation_service.get_conversation(
            payload.conversation_id, owner_id=current_user.id
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        ) from exc

    def event_stream() -> Iterator[str]:
        for event_name, data in chat_service.stream_chat(
            payload.conversation_id, payload.message, owner_id=current_user.id
        ):
            yield format_sse_event(event_name, data)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )
