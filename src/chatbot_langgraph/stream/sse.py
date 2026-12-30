from __future__ import annotations

import json
from typing import Any

EVENT_TOKEN = "token"
EVENT_DONE = "done"
EVENT_ERROR = "error"

SSE_HEADERS: dict[str, str] = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def format_sse_event(event: str, data: dict[str, Any]) -> str:
    """Serialize a named Server-Sent Event frame with a JSON-encoded payload."""
    if not event or any(ch in event for ch in ("\r", "\n")):
        raise ValueError("SSE event name must be non-empty and single-line.")
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"
