from __future__ import annotations

from ..config import get_settings
from .postgres import setup_postgres_checkpointer


def main() -> None:
    """CLI entry point to initialize LangGraph PostgreSQL checkpoint tables."""
    settings = get_settings()
    setup_postgres_checkpointer(settings.psycopg_database_url())
    print("LangGraph PostgreSQL checkpoint schema setup complete.")


if __name__ == "__main__":
    main()
