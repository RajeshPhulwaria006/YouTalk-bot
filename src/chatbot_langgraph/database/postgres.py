from __future__ import annotations

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg_pool import ConnectionPool
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from ..config import normalize_psycopg_url, normalize_sqlalchemy_url


def create_sqlalchemy_engine(
    database_url: str,
    *,
    pool_size: int = 5,
    max_overflow: int = 10,
) -> Engine:
    """Create a SQLAlchemy engine for application metadata tables."""
    sa_url = normalize_sqlalchemy_url(database_url)
    return create_engine(
        sa_url,
        pool_pre_ping=True,
        pool_size=pool_size,
        max_overflow=max_overflow,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a SQLAlchemy session factory bound to ``engine``."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def create_checkpoint_pool(
    database_url: str,
    *,
    min_size: int = 1,
    max_size: int = 10,
) -> ConnectionPool:
    """Create and open a psycopg connection pool configured for PostgresSaver."""
    pg_url = normalize_psycopg_url(database_url)
    pool = ConnectionPool(
        conninfo=pg_url,
        min_size=min_size,
        max_size=max_size,
        kwargs={"autocommit": True, "prepare_threshold": 0},
        open=True,
    )
    return pool


def create_postgres_checkpointer(pool: ConnectionPool) -> PostgresSaver:
    """Build a PostgresSaver backed by an existing psycopg ConnectionPool."""
    return PostgresSaver(conn=pool)


def setup_postgres_checkpointer(database_url: str) -> None:
    """Explicitly run LangGraph's idempotent PostgreSQL checkpoint schema setup.

    Run this during deployment or local bootstrap — never on every request.
    """
    pg_url = normalize_psycopg_url(database_url)
    with PostgresSaver.from_conn_string(pg_url) as saver:
        saver.setup()
