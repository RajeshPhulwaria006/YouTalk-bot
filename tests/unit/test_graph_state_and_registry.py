from __future__ import annotations

import uuid

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.tools import tool

from chatbot_langgraph.graph.prompts import apply_system_prompt
from chatbot_langgraph.graph.routing import route_after_chat
from chatbot_langgraph.graph.state import normalize_thread_id
from chatbot_langgraph.graph.tools import ToolRegistry, get_default_tool_registry


@tool
def echo_tool(text: str) -> str:
    """Echo input text back safely for testing."""
    return text


def test_normalize_thread_id_accepts_uuid_and_str() -> None:
    raw_uuid = uuid.uuid4()
    assert normalize_thread_id(raw_uuid) == str(raw_uuid)
    assert normalize_thread_id("  thread-123  ") == "thread-123"


def test_normalize_thread_id_rejects_blank() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        normalize_thread_id("   ")


def test_apply_system_prompt_prepends_once() -> None:
    human = HumanMessage(content="hi")
    result = apply_system_prompt([human], "Be concise.")
    assert isinstance(result[0], SystemMessage)
    assert result[0].content == "Be concise."
    assert result[1] == human

    # Calling again does not duplicate the system prompt.
    second = apply_system_prompt(result, "Be concise.")
    assert len(second) == 2


def test_tool_registry_register_lookup_and_duplicate_rejection() -> None:
    registry = ToolRegistry()
    assert not registry
    assert len(registry) == 0

    registry.register(echo_tool)
    assert bool(registry)
    assert registry.names == ("echo_tool",)
    assert registry.get("echo_tool") is echo_tool
    assert registry.get("missing") is None

    with pytest.raises(ValueError, match="already registered"):
        registry.register(echo_tool)


def test_default_tool_registry_starts_empty() -> None:
    registry = get_default_tool_registry()
    assert registry.list_tools() == []


def test_route_after_chat_cases() -> None:
    assert route_after_chat({"messages": []}) == "end"
    assert route_after_chat({"messages": [HumanMessage(content="hello")]}) == "end"
    assert route_after_chat({"messages": [AIMessage(content="done")]}) == "end"

    with_tool_call = AIMessage(
        content="",
        tool_calls=[{"name": "echo_tool", "args": {"text": "hi"}, "id": "call_1"}],
    )
    assert route_after_chat({"messages": [with_tool_call]}) == "tools"
