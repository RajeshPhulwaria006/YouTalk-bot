from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, inspect

from chatbot_langgraph.api import create_app
from chatbot_langgraph.config import (
    Settings,
    normalize_psycopg_url,
    normalize_sqlalchemy_url,
)
from chatbot_langgraph.database import (
    SQLAlchemyConversationRepository,
    create_session_factory,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_database_url_normalization() -> None:
    assert (
        normalize_psycopg_url("postgresql+psycopg://u:p@localhost:5432/db")
        == "postgresql://u:p@localhost:5432/db"
    )
    assert (
        normalize_psycopg_url("postgresql://u:p@localhost:5432/db")
        == "postgresql://u:p@localhost:5432/db"
    )
    assert (
        normalize_sqlalchemy_url("postgresql://u:p@localhost:5432/db")
        == "postgresql+psycopg://u:p@localhost:5432/db"
    )
    assert (
        normalize_sqlalchemy_url("postgres://u:p@localhost:5432/db")
        == "postgresql+psycopg://u:p@localhost:5432/db"
    )


def test_require_database_url_validation() -> None:
    missing = Settings(_env_file=None, database_url=None)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        missing.require_database_url()

    blank = Settings(_env_file=None, database_url=SecretStr("   "))
    with pytest.raises(ValueError, match="empty"):
        blank.require_database_url()

    valid = Settings(
        _env_file=None,
        database_url=SecretStr("postgresql://secret_user:secret_pass@localhost:5432/db"),
    )
    assert "secret_pass" not in repr(valid)
    assert valid.psycopg_database_url() == "postgresql://secret_user:secret_pass@localhost:5432/db"
    assert (
        valid.sqlalchemy_database_url()
        == "postgresql+psycopg://secret_user:secret_pass@localhost:5432/db"
    )


def test_postgres_backend_fails_fast_without_database_url() -> None:
    settings = Settings(
        _env_file=None,
        persistence_backend="postgres",
        database_url=None,
        groq_api_key=SecretStr("dummy"),
    )
    app = create_app(settings=settings)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        with TestClient(app):
            pass


def test_alembic_migrations_and_sqlalchemy_repository(tmp_path: Path) -> None:
    db_path = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_path}"

    alembic_cfg = Config(str(REPO_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    # Upgrade from an empty database (0001 + 0002).
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert "conversations" in tables
        assert "users" in tables
        indexes = {idx["name"] for idx in inspector.get_indexes("conversations")}
        assert "idx_conversations_updated_at" in indexes
        assert "idx_conversations_owner_updated" in indexes

        repo = SQLAlchemyConversationRepository(create_session_factory(engine))
        assert repo.ping() is True

        rec1 = repo.create(title="One")
        rec2 = repo.create(title="Two")
        assert repo.get(uuid4()) is None
        assert repo.get(rec1.id) is not None

        listed = repo.list_all()
        assert {r.id for r in listed} == {rec1.id, rec2.id}

        renamed = repo.update_title(rec1.id, "One updated")
        assert renamed is not None
        assert renamed.title == "One updated"
        repo.touch(rec2.id)

        assert repo.delete(rec1.id) is True
        assert repo.delete(rec1.id) is False
        assert repo.get(rec1.id) is None
    finally:
        engine.dispose()

    # Verify downgrade removes the schema cleanly.
    command.downgrade(alembic_cfg, "base")
    engine2 = create_engine(db_url)
    try:
        assert "conversations" not in inspect(engine2).get_table_names()
    finally:
        engine2.dispose()
