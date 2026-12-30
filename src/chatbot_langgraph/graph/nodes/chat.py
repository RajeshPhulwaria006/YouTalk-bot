from __future__ import annotations

from collections.abc import Callable

from langchain_core.language_models.chat_models import BaseChatModel

from ..prompts import apply_system_prompt
from ..state import ChatState


def make_chat_node(
    llm: BaseChatModel,
    *,
    system_prompt: str | None = None,
) -> Callable[[ChatState], dict[str, list]]:
    """Create a single-responsibility chat node bound to the provided LLM."""

    def chat_node(state: ChatState) -> dict[str, list]:
        messages = apply_system_prompt(state["messages"], system_prompt)
        response = llm.invoke(messages)
        return {"messages": [response]}

    return chat_node
