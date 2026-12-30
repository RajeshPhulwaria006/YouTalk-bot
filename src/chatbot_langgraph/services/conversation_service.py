from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph

from ..graph.state import normalize_thread_id

DEFAULT_CONVERSATION_TITLE = "New conversation"


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class ConversationRecord:
    """Application-level conversation metadata separate from graph checkpoints."""

    id: UUID
    owner_id: UUID | None
    thread_id: str
    title: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class MessageRecord:
    """Public representation of a persisted conversation message."""

    role: str
    content: str


class ConversationNotFoundError(LookupError):
    """Raised when a conversation ID does not exist or is not owned by the caller."""


class ConversationRepository(Protocol):
    """Storage interface for conversation metadata."""

    def setup(self) -> None: ...
    def create(
        self, *, title: str, owner_id: UUID | None = None
    ) -> ConversationRecord: ...
    def list_all(self, *, owner_id: UUID | None = None) -> list[ConversationRecord]: ...
    def get(
        self, conversation_id: UUID, *, owner_id: UUID | None = None
    ) -> ConversationRecord | None: ...
    def update_title(
        self, conversation_id: UUID, title: str, *, owner_id: UUID | None = None
    ) -> ConversationRecord | None: ...
    def touch(self, conversation_id: UUID) -> None: ...
    def delete(
        self, conversation_id: UUID, *, owner_id: UUID | None = None
    ) -> bool: ...
    def ping(self) -> bool: ...


class SQLiteConversationRepository:
    """Local SQLite repository for development and tests.

    Stores metadata in a dedicated ``conversations`` table, separate from
    LangGraph's internal ``checkpoints`` and ``writes`` tables.
    """

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row

    def setup(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    owner_id TEXT,
                    thread_id TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            # Migrate existing local SQLite databases created before owner_id existed.
            columns = {
                row["name"]
                for row in self._conn.execute("PRAGMA table_info(conversations)").fetchall()
            }
            if "owner_id" not in columns:
                self._conn.execute("ALTER TABLE conversations ADD COLUMN owner_id TEXT")
            self._conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_conversations_updated_at
                ON conversations (updated_at DESC)
                """
            )
            self._conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_conversations_owner_updated
                ON conversations (owner_id, updated_at DESC)
                """
            )

    def _row_to_record(self, row: sqlite3.Row) -> ConversationRecord:
        return ConversationRecord(
            id=UUID(row["id"]),
            owner_id=UUID(row["owner_id"]) if row["owner_id"] else None,
            thread_id=row["thread_id"],
            title=row["title"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def create(
        self, *, title: str, owner_id: UUID | None = None
    ) -> ConversationRecord:
        now = _utc_now()
        conversation_id = uuid4()
        thread_id = normalize_thread_id(uuid4())
        iso_now = now.isoformat()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO conversations (id, owner_id, thread_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(conversation_id),
                    str(owner_id) if owner_id else None,
                    thread_id,
                    title,
                    iso_now,
                    iso_now,
                ),
            )
        return ConversationRecord(
            id=conversation_id,
            owner_id=owner_id,
            thread_id=thread_id,
            title=title,
            created_at=now,
            updated_at=now,
        )

    def list_all(self, *, owner_id: UUID | None = None) -> list[ConversationRecord]:
        if owner_id is not None:
            rows = self._conn.execute(
                """
                SELECT id, owner_id, thread_id, title, created_at, updated_at
                FROM conversations
                WHERE owner_id = ?
                ORDER BY updated_at DESC
                """,
                (str(owner_id),),
            ).fetchall()
        else:
            rows = self._conn.execute(
                """
                SELECT id, owner_id, thread_id, title, created_at, updated_at
                FROM conversations
                ORDER BY updated_at DESC
                """
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def get(
        self, conversation_id: UUID, *, owner_id: UUID | None = None
    ) -> ConversationRecord | None:
        if owner_id is not None:
            row = self._conn.execute(
                """
                SELECT id, owner_id, thread_id, title, created_at, updated_at
                FROM conversations
                WHERE id = ? AND owner_id = ?
                """,
                (str(conversation_id), str(owner_id)),
            ).fetchone()
        else:
            row = self._conn.execute(
                """
                SELECT id, owner_id, thread_id, title, created_at, updated_at
                FROM conversations
                WHERE id = ?
                """,
                (str(conversation_id),),
            ).fetchone()
        return self._row_to_record(row) if row is not None else None

    def update_title(
        self, conversation_id: UUID, title: str, *, owner_id: UUID | None = None
    ) -> ConversationRecord | None:
        now = _utc_now().isoformat()
        with self._conn:
            if owner_id is not None:
                cursor = self._conn.execute(
                    """
                    UPDATE conversations
                    SET title = ?, updated_at = ?
                    WHERE id = ? AND owner_id = ?
                    """,
                    (title, now, str(conversation_id), str(owner_id)),
                )
            else:
                cursor = self._conn.execute(
                    """
                    UPDATE conversations
                    SET title = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (title, now, str(conversation_id)),
                )
        if cursor.rowcount == 0:
            return None
        return self.get(conversation_id, owner_id=owner_id)

    def touch(self, conversation_id: UUID) -> None:
        now = _utc_now().isoformat()
        with self._conn:
            self._conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (now, str(conversation_id)),
            )

    def delete(
        self, conversation_id: UUID, *, owner_id: UUID | None = None
    ) -> bool:
        with self._conn:
            if owner_id is not None:
                cursor = self._conn.execute(
                    "DELETE FROM conversations WHERE id = ? AND owner_id = ?",
                    (str(conversation_id), str(owner_id)),
                )
            else:
                cursor = self._conn.execute(
                    "DELETE FROM conversations WHERE id = ?",
                    (str(conversation_id),),
                )
        return cursor.rowcount > 0

    def ping(self) -> bool:
        self._conn.execute("SELECT 1").fetchone()
        return True

    def close(self) -> None:
        self._conn.close()


class ConversationService:
    """Application use cases for conversation lifecycle and ownership isolation."""

    def __init__(
        self,
        repository: ConversationRepository,
        graph: CompiledStateGraph,
    ) -> None:
        self._repository = repository
        self._graph = graph

    def create_conversation(
        self, title: str | None = None, *, owner_id: UUID | None = None
    ) -> ConversationRecord:
        cleaned = (title or "").strip() or DEFAULT_CONVERSATION_TITLE
        return self._repository.create(title=cleaned, owner_id=owner_id)

    def list_conversations(
        self, *, owner_id: UUID | None = None
    ) -> list[ConversationRecord]:
        return self._repository.list_all(owner_id=owner_id)

    def get_conversation(
        self, conversation_id: UUID, *, owner_id: UUID | None = None
    ) -> ConversationRecord:
        record = self._repository.get(conversation_id, owner_id=owner_id)
        if record is None:
            raise ConversationNotFoundError(f"Conversation {conversation_id} not found.")
        return record

    def get_conversation_with_messages(
        self, conversation_id: UUID, *, owner_id: UUID | None = None
    ) -> tuple[ConversationRecord, list[MessageRecord]]:
        record = self.get_conversation(conversation_id, owner_id=owner_id)
        state = self._graph.get_state(
            config={"configurable": {"thread_id": record.thread_id}}
        )
        raw_messages = state.values.get("messages", []) if state and state.values else []
        messages: list[MessageRecord] = []
        for msg in raw_messages:
            if isinstance(msg, HumanMessage):
                messages.append(MessageRecord(role="user", content=str(msg.content)))
            elif isinstance(msg, AIMessage) and msg.content:
                messages.append(MessageRecord(role="assistant", content=str(msg.content)))
        return record, messages

    def rename_conversation(
        self, conversation_id: UUID, title: str, *, owner_id: UUID | None = None
    ) -> ConversationRecord:
        cleaned = title.strip()
        if not cleaned:
            raise ValueError("Conversation title must not be empty.")
        updated = self._repository.update_title(
            conversation_id, cleaned, owner_id=owner_id
        )
        if updated is None:
            raise ConversationNotFoundError(f"Conversation {conversation_id} not found.")
        return updated

    def touch_conversation(self, conversation_id: UUID) -> None:
        self._repository.touch(conversation_id)

    def delete_conversation(
        self, conversation_id: UUID, *, owner_id: UUID | None = None
    ) -> None:
        if not self._repository.delete(conversation_id, owner_id=owner_id):
            raise ConversationNotFoundError(f"Conversation {conversation_id} not found.")
