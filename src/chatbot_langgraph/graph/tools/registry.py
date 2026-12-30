from __future__ import annotations

from langchain_core.tools import BaseTool


class ToolRegistry:
    """Explicit registry of LangGraph-compatible tools.

    Tools must be registered deliberately; there is no dynamic filesystem
    scanning or automatic importing. Duplicate tool names are rejected.
    """

    def __init__(self, tools: list[BaseTool] | None = None) -> None:
        self._tools: dict[str, BaseTool] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: BaseTool) -> None:
        """Register a tool by its unique name."""
        if not tool.name or not tool.name.strip():
            raise ValueError("Tool name must be a non-empty string.")
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' is already registered.")
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        """Look up a registered tool by name."""
        return self._tools.get(name)

    def list_tools(self) -> list[BaseTool]:
        """Return registered tools in insertion order."""
        return list(self._tools.values())

    @property
    def names(self) -> tuple[str, ...]:
        """Return registered tool names in insertion order."""
        return tuple(self._tools.keys())

    def __len__(self) -> int:
        return len(self._tools)

    def __bool__(self) -> bool:
        return bool(self._tools)


def get_default_tool_registry() -> ToolRegistry:
    """Return the default application tool registry.

    Starts empty by default. Register vetted, least-privilege tools here.
    """
    return ToolRegistry()
