from __future__ import annotations

from pathlib import Path

import pytest
from conftest import FakeStreamingChatModel
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from chatbot_langgraph.api import create_app
from chatbot_langgraph.config import Settings
from chatbot_langgraph.graph.builder import build_chat_graph
from chatbot_langgraph.services import SQLiteConversationRepository


def test_production_rejects_wildcard_cors() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        cors_origins=["*"],
    )
    with pytest.raises(ValueError, match="Wildcard CORS_ORIGINS"):
        create_app(settings=settings)


def test_request_id_header_generated_and_propagated(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        rate_limit_requests_per_minute=0,
    )
    repo = SQLiteConversationRepository(tmp_path / "req.db")
    repo.setup()
    graph = build_chat_graph(FakeStreamingChatModel(), checkpointer=InMemorySaver())
    app = create_app(settings=settings, graph=graph, conversation_repo=repo)
    try:
        with TestClient(app) as client:
            r1 = client.get("/health/live")
            assert r1.status_code == 200
            assert r1.headers.get("X-Request-ID")

            r2 = client.get("/health/live", headers={"X-Request-ID": "trace-abc-123"})
            assert r2.status_code == 200
            assert r2.headers["X-Request-ID"] == "trace-abc-123"
    finally:
        repo.close()


def test_rate_limit_blocks_excess_chat_requests_but_allows_health(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        rate_limit_requests_per_minute=2,
    )
    repo = SQLiteConversationRepository(tmp_path / "rl.db")
    repo.setup()
    graph = build_chat_graph(FakeStreamingChatModel(), checkpointer=InMemorySaver())
    app = create_app(settings=settings, graph=graph, conversation_repo=repo)
    try:
        with TestClient(app) as client:
            conv_id = client.post("/api/v1/conversations", json={}).json()["id"]

            assert (
                client.post(
                    "/api/v1/chat",
                    json={"conversation_id": conv_id, "message": "one"},
                ).status_code
                == 200
            )
            assert (
                client.post(
                    "/api/v1/chat",
                    json={"conversation_id": conv_id, "message": "two"},
                ).status_code
                == 200
            )

            blocked = client.post(
                "/api/v1/chat",
                json={"conversation_id": conv_id, "message": "three"},
            )
            assert blocked.status_code == 429
            assert "Retry-After" in blocked.headers

            # Health endpoints must remain unthrottled.
            assert client.get("/health/live").status_code == 200
    finally:
        repo.close()
