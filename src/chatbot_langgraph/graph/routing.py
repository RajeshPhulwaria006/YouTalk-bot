from __future__ import annotations

from typing import Literal

from langchain_core.messages import AIMessage

from .state import ChatState

RouteAfterChat = Literal["tools", "end"]


def route_after_chat(state: ChatState) -> RouteAfterChat:
    """Route to the tool node when the last AI message requests tool calls.

    Falls back to ``"end"`` whenever there are no messages, the last message is
    not an ``AIMessage``, or no tool calls are requested.
    """
    messages = state.get("messages", [])
    if not messages:
        return "end"

    last_message = messages[-1]
    if isinstance(last_message, AIMessage) and getattr(last_message, "tool_calls", None):
        return "tools"
    return "end"
