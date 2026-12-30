from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode

from .nodes import make_chat_node
from .routing import route_after_chat
from .state import ChatState
from .tools import ToolRegistry

CHAT_NODE = "chat_node"
TOOLS_NODE = "tools"


def build_chat_graph(
    llm: BaseChatModel,
    checkpointer: BaseCheckpointSaver | None = None,
    *,
    system_prompt: str | None = None,
    tool_registry: ToolRegistry | None = None,
) -> CompiledStateGraph:
    """Assemble and compile the conversational LangGraph workflow.

    When ``tool_registry`` contains registered tools, the model is bound to
    those tools and a conditional edge routes tool-calling responses to a
    ``ToolNode`` before returning to ``chat_node``. Otherwise the graph uses
    the minimal ``START -> chat_node -> END`` topology.
    """
    tools = tool_registry.list_tools() if tool_registry else []
    active_llm = llm.bind_tools(tools) if tools else llm

    graph = StateGraph(ChatState)
    graph.add_node(CHAT_NODE, make_chat_node(active_llm, system_prompt=system_prompt))
    graph.add_edge(START, CHAT_NODE)

    if tools:
        graph.add_node(TOOLS_NODE, ToolNode(tools))
        graph.add_conditional_edges(
            CHAT_NODE,
            route_after_chat,
            {"tools": TOOLS_NODE, "end": END},
        )
        graph.add_edge(TOOLS_NODE, CHAT_NODE)
    else:
        graph.add_edge(CHAT_NODE, END)

    return graph.compile(checkpointer=checkpointer)
