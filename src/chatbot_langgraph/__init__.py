from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .workflow import chatbot, threads

__all__ = ["chatbot", "threads"]


def __getattr__(name: str) -> Any:
    """Lazily expose legacy top-level symbols without import-time side effects."""
    if name in ("chatbot", "threads"):
        from . import workflow

        return getattr(workflow, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
