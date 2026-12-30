from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver

from chatbot_langgraph.db_ops import list_thread_ids
from chatbot_langgraph.graph.builder import build_chat_graph
from chatbot_langgraph.graph.tools import ToolRegistry


class FakeChatModel:
    """Minimal deterministic stand-in for a LangChain chat model."""

    def __init__(self, reply_prefix: str = "Echo: ") -> None:
        self.reply_prefix = reply_prefix
        self.seen_messages: list[list[BaseMessage]] = []

    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        self.seen_messages.append(list(messages))
        last_human = next(
            (m.content for m in reversed(messages) if isinstance(m, HumanMessage)),
            "",
        )
        return AIMessage(content=f"{self.reply_prefix}{last_human}")

    def bind_tools(self, tools: list[Any]) -> FakeToolCallingModel:
        return FakeToolCallingModel(tools)


class FakeToolCallingModel:
    """Calls a single tool once, then returns its output as an AIMessage."""

    def __init__(self, tools: list[Any]) -> None:
        self.tools = tools

    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        if any(m.type == "tool" for m in messages):
            tool_msg = next(m for m in reversed(messages) if m.type == "tool")
            return AIMessage(content=f"Result: {tool_msg.content}")
        return AIMessage(
            content="",
            tool_calls=[
                {"name": self.tools[0].name, "args": {"a": 2, "b": 3}, "id": "call_1"}
            ],
        )


@tool
def add_numbers(a: int, b: int) -> int:
    """Add two integers together."""
    return a + b


def test_importing_package_has_no_side_effects() -> None:
    import chatbot_langgraph
    from chatbot_langgraph import workflow

    assert workflow._default_runtime is None
    assert "chatbot" not in chatbot_langgraph.__dict__


def test_graph_compiles_and_persists_with_in_memory_saver() -> None:
    llm = FakeChatModel()
    checkpointer = InMemorySaver()
    graph = build_chat_graph(llm, checkpointer=checkpointer, system_prompt="System note")

    config = {"configurable": {"thread_id": "thread-alpha"}}
    out1 = graph.invoke({"messages": [HumanMessage(content="first")]}, config=config)
    assert out1["messages"][-1].content == "Echo: first"
    assert llm.seen_messages[0][0].type == "system"

    out2 = graph.invoke({"messages": [HumanMessage(content="second")]}, config=config)
    assert out2["messages"][-1].content == "Echo: second"
    state = graph.get_state(config=config)
    assert len(state.values["messages"]) == 4


def test_graph_executes_registered_tool_and_returns_result() -> None:
    registry = ToolRegistry([add_numbers])
    graph = build_chat_graph(
        FakeChatModel(),
        checkpointer=InMemorySaver(),
        tool_registry=registry,
    )

    out = graph.invoke(
        {"messages": [HumanMessage(content="add 2 and 3")]},
        config={"configurable": {"thread_id": "tool-thread"}},
    )
    assert out["messages"][-1].content == "Result: 5"


def test_sqlite_checkpointer_persists_across_reinstantiation(tmp_path: Path) -> None:
    db_path = tmp_path / "test_chat.db"

    conn1 = sqlite3.connect(db_path, check_same_thread=False)
    saver1 = SqliteSaver(conn=conn1)
    saver1.setup()
    graph1 = build_chat_graph(FakeChatModel(), checkpointer=saver1)
    graph1.invoke(
        {"messages": [HumanMessage(content="persist me")]},
        config={"configurable": {"thread_id": "persist-1"}},
    )
    conn1.close()

    conn2 = sqlite3.connect(db_path, check_same_thread=False)
    saver2 = SqliteSaver(conn=conn2)
    graph2 = build_chat_graph(FakeChatModel(), checkpointer=saver2)
    threads = list_thread_ids(saver2)
    assert threads == ["persist-1"]

    state = graph2.get_state(config={"configurable": {"thread_id": "persist-1"}})
    assert [m.content for m in state.values["messages"]] == [
        "persist me",
        "Echo: persist me",
    ]
    conn2.close()
