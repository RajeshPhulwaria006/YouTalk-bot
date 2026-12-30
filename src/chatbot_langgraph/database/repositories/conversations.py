from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from ...graph.state import normalize_thread_id
from ...services.conversation_service import ConversationRecord
from ..models import Conversation


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _to_record(model: Conversation) -> ConversationRecord:
    return ConversationRecord(
        id=model.id,
        owner_id=model.owner_id,
        thread_id=model.thread_id,
        title=model.title,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class SQLAlchemyConversationRepository:
    """PostgreSQL/SQLAlchemy repository for conversation metadata.

    Schema creation/evolution is owned by Alembic migrations; ``setup()`` is
    intentionally a no-op to avoid competing schema management systems.
    """

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def setup(self) -> None:
        """No-op: schema migrations are managed by Alembic."""

    def create(
        self, *, title: str, owner_id: UUID | None = None
    ) -> ConversationRecord:
        now = _utc_now()
        model = Conversation(
            id=uuid4(),
            owner_id=owner_id,
            thread_id=normalize_thread_id(uuid4()),
            title=title,
            created_at=now,
            updated_at=now,
        )
        with self._session_factory() as session:
            session.add(model)
            session.commit()
            return _to_record(model)

    def list_all(self, *, owner_id: UUID | None = None) -> list[ConversationRecord]:
        stmt = select(Conversation)
        if owner_id is not None:
            stmt = stmt.where(Conversation.owner_id == owner_id)
        stmt = stmt.order_by(Conversation.updated_at.desc())
        with self._session_factory() as session:
            rows = session.scalars(stmt).all()
            return [_to_record(row) for row in rows]

    def get(
        self, conversation_id: UUID, *, owner_id: UUID | None = None
    ) -> ConversationRecord | None:
        stmt = select(Conversation).where(Conversation.id == conversation_id)
        if owner_id is not None:
            stmt = stmt.where(Conversation.owner_id == owner_id)
        with self._session_factory() as session:
            model = session.scalars(stmt).first()
            return _to_record(model) if model is not None else None

    def update_title(
        self, conversation_id: UUID, title: str, *, owner_id: UUID | None = None
    ) -> ConversationRecord | None:
        stmt = select(Conversation).where(Conversation.id == conversation_id)
        if owner_id is not None:
            stmt = stmt.where(Conversation.owner_id == owner_id)
        with self._session_factory() as session:
            model = session.scalars(stmt).first()
            if model is None:
                return None
            model.title = title
            model.updated_at = _utc_now()
            session.commit()
            return _to_record(model)

    def touch(self, conversation_id: UUID) -> None:
        with self._session_factory() as session:
            model = session.get(Conversation, conversation_id)
            if model is None:
                return
            model.updated_at = _utc_now()
            session.commit()

    def delete(
        self, conversation_id: UUID, *, owner_id: UUID | None = None
    ) -> bool:
        stmt = select(Conversation).where(Conversation.id == conversation_id)
        if owner_id is not None:
            stmt = stmt.where(Conversation.owner_id == owner_id)
        with self._session_factory() as session:
            model = session.scalars(stmt).first()
            if model is None:
                return False
            session.delete(model)
            session.commit()
            return True

    def ping(self) -> bool:
        with self._session_factory() as session:
            session.execute(text("SELECT 1")).scalar_one()
        return True
