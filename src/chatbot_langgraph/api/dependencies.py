from __future__ import annotations

from fastapi import Request

from ..config import Settings
from ..services import ChatService, ConversationService


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_conversation_service(request: Request) -> ConversationService:
    return request.app.state.conversation_service


def get_chat_service(request: Request) -> ChatService:
    return request.app.state.chat_service
