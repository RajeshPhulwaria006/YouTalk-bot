from __future__ import annotations

import sqlite3
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

ROOT = Path(__file__).resolve().parents[2]
DB_DIR = ROOT / "src" / "database"


def connect(db_name: str) -> SqliteSaver:
    """Open a SQLite-backed LangGraph checkpointer under src/database/."""
    DB_DIR.mkdir(exist_ok=True, parents=True)
    db_path = DB_DIR / db_name
    conn = sqlite3.connect(db_path, check_same_thread=False)
    checkpointer = SqliteSaver(conn=conn)
    checkpointer.setup()
    return checkpointer


def list_thread_ids(checkpointer: SqliteSaver) -> list[str]:
    """Return unique persisted thread IDs normalized as strings."""
    threads: list[str] = []
    seen: set[str] = set()
    for checkpoint in checkpointer.list(None):
        thread_id = str(checkpoint.config["configurable"]["thread_id"])
        if thread_id not in seen:
            seen.add(thread_id)
            threads.append(thread_id)
    return threads


def get_threadID(checkpointer: SqliteSaver) -> list[str]:
    """Backwards-compatible alias for ``list_thread_ids``."""
    return list_thread_ids(checkpointer)
