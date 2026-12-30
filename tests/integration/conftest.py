from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from pydantic import SecretStr

from chatbot_langgraph.api import create_app
from chatbot_langgraph.auth import SQLiteUserRepository
from chatbot_langgraph.config import Settings
from chatbot_langgraph.graph.builder import build_chat_graph
from chatbot_langgraph.services import SQLiteConversationRepository

TEST_JWT_SECRET = "test-secret-key-at-least-32-characters-long"


class FakeStreamingChatModel:
    """Deterministic fake model supporting both ``invoke`` and ``stream``."""

    def __init__(self, *, should_fail: bool = False, empty: bool = False) -> None:
        self.should_fail = should_fail
        self.empty = empty

    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        if self.should_fail:
            raise RuntimeError("SECRET_PROVIDER_FAILURE_12345")
        if self.empty:
            return AIMessage(content="")
        last_human = next(
            (m.content for m in reversed(messages) if isinstance(m, HumanMessage)),
            "",
        )
        return AIMessage(content=f"Reply: {last_human}")

    def stream(self, messages: list[BaseMessage]) -> Iterator[AIMessage]:
        if self.should_fail:
            raise RuntimeError("SECRET_PROVIDER_FAILURE_12345")
        if self.empty:
            return
        last_human = next(
            (m.content for m in reversed(messages) if isinstance(m, HumanMessage)),
            "",
        )
        for token in ("Reply: ", str(last_human)):
            yield AIMessage(content=token)


def parse_sse_events(raw_body: str) -> list[tuple[str, dict[str, Any]]]:
    """Parse SSE frames into ``(event_name, json_payload)`` tuples."""
    events: list[tuple[str, dict[str, Any]]] = []
    for block in raw_body.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = ""
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line.removeprefix("event:").strip()
            elif line.startswith("data:"):
                data_lines.append(line.removeprefix("data:").strip())
        assert event_name, f"Missing event name in SSE block: {block!r}"
        payload = json.loads("\n".join(data_lines))
        events.append((event_name, payload))
    return events


def register_and_get_headers(
    client: TestClient,
    *,
    email: str = "alice@example.com",
    password: str = "strongpassword123",
    display_name: str = "Alice",
) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": display_name},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def login_and_get_headers(
    client: TestClient,
    *,
    email: str = "alice@example.com",
    password: str = "strongpassword123",
) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_test_client(
    tmp_path: Path,
    *,
    should_fail: bool = False,
    empty: bool = False,
    max_message_chars: int = 8000,
    rate_limit_requests_per_minute: int = 60,
    persistent_sqlite: bool = False,
) -> tuple[TestClient, SQLiteConversationRepository, SQLiteUserRepository, sqlite3.Connection | None]:
    settings = Settings(
        _env_file=None,
        groq_api_key=None,
        max_message_chars=max_message_chars,
        rate_limit_requests_per_minute=rate_limit_requests_per_minute,
        cors_origins=["http://localhost:5173"],
        jwt_secret_key=SecretStr(TEST_JWT_SECRET),
    )
    db_path = tmp_path / "app.db"
    user_repo = SQLiteUserRepository(db_path)
    user_repo.setup()
    repo = SQLiteConversationRepository(db_path)
    repo.setup()

    conn: sqlite3.Connection | None = None
    if persistent_sqlite:
        conn = sqlite3.connect(db_path, check_same_thread=False)
        saver = SqliteSaver(conn=conn)
        saver.setup()
    else:
        saver = InMemorySaver()

    graph = build_chat_graph(
        FakeStreamingChatModel(should_fail=should_fail, empty=empty),
        checkpointer=saver,
    )
    app = create_app(
        settings=settings,
        graph=graph,
        conversation_repo=repo,
        user_repo=user_repo,
    )
    return TestClient(app), repo, user_repo, conn
