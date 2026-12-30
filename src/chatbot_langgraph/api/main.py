from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langgraph.graph.state import CompiledStateGraph

from ..config import Settings, get_settings
from ..database import (
    SQLAlchemyConversationRepository,
    create_checkpoint_pool,
    create_postgres_checkpointer,
    create_session_factory,
    create_sqlalchemy_engine,
)
from ..db_ops import DB_DIR, connect
from ..graph import (
    DEFAULT_SYSTEM_PROMPT,
    build_chat_graph,
    build_chat_model,
    get_default_tool_registry,
)
from ..services import (
    ChatService,
    ConversationRepository,
    ConversationService,
    SQLiteConversationRepository,
)
from .middleware import InMemoryRateLimitMiddleware, RequestContextMiddleware
from .routes import chat, conversations, health

logger = logging.getLogger(__name__)


def create_app(
    *,
    settings: Settings | None = None,
    graph: CompiledStateGraph | None = None,
    conversation_repo: ConversationRepository | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application.

    Phase 2 runs in single-user, local-only mode backed by SQLite when no
    injected ``graph`` or ``conversation_repo`` is supplied. PostgreSQL and
    authentication are scheduled for later phases.
    """
    cfg = settings or get_settings()
    cfg.validate_production_cors()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        owned_sqlite_checkpointer = None
        owned_sqlite_repo: SQLiteConversationRepository | None = None
        owned_pg_pool = None
        owned_sa_engine = None

        active_repo = conversation_repo
        active_graph = graph

        try:
            if cfg.persistence_backend == "postgres":
                # Fail fast if DATABASE_URL is missing; never fall back to SQLite.
                db_url = cfg.require_database_url()
                if active_repo is None:
                    owned_sa_engine = create_sqlalchemy_engine(db_url)
                    active_repo = SQLAlchemyConversationRepository(
                        create_session_factory(owned_sa_engine)
                    )
                if active_graph is None:
                    owned_pg_pool = create_checkpoint_pool(
                        db_url,
                        min_size=cfg.db_pool_min_size,
                        max_size=cfg.db_pool_max_size,
                    )
                    saver = create_postgres_checkpointer(owned_pg_pool)
                    llm = build_chat_model(cfg)
                    active_graph = build_chat_graph(
                        llm,
                        checkpointer=saver,
                        system_prompt=DEFAULT_SYSTEM_PROMPT,
                        tool_registry=get_default_tool_registry(),
                    )
            else:
                if active_repo is None:
                    owned_sqlite_repo = SQLiteConversationRepository(
                        DB_DIR / cfg.sqlite_db_name
                    )
                    owned_sqlite_repo.setup()
                    active_repo = owned_sqlite_repo
                if active_graph is None:
                    owned_sqlite_checkpointer = connect(cfg.sqlite_db_name)
                    llm = build_chat_model(cfg)
                    active_graph = build_chat_graph(
                        llm,
                        checkpointer=owned_sqlite_checkpointer,
                        system_prompt=DEFAULT_SYSTEM_PROMPT,
                        tool_registry=get_default_tool_registry(),
                    )

            conv_service = ConversationService(active_repo, active_graph)
            chat_service = ChatService(active_graph, conv_service)

            app.state.settings = cfg
            app.state.graph = active_graph
            app.state.conversation_repo = active_repo
            app.state.conversation_service = conv_service
            app.state.chat_service = chat_service

            yield
        finally:
            if owned_sqlite_checkpointer is not None and hasattr(
                owned_sqlite_checkpointer, "conn"
            ):
                owned_sqlite_checkpointer.conn.close()
            if owned_sqlite_repo is not None:
                owned_sqlite_repo.close()
            if owned_pg_pool is not None:
                owned_pg_pool.close()
            if owned_sa_engine is not None:
                owned_sa_engine.dispose()

    app = FastAPI(
        title="YouTalk-bot API",
        version="0.2.0",
        description=(
            "FastAPI backend for YouTalk-bot (LangGraph conversational AI). "
            "Currently single-user/local-only without authentication."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )
    app.add_middleware(
        InMemoryRateLimitMiddleware,
        requests_per_minute=cfg.rate_limit_requests_per_minute,
    )
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected internal error occurred."},
        )

    app.include_router(health.router)
    app.include_router(conversations.router)
    app.include_router(chat.router)

    return app


def run() -> None:
    """Start the FastAPI backend with Uvicorn."""
    import uvicorn

    uvicorn.run(
        "chatbot_langgraph.api:create_app",
        factory=True,
        host="127.0.0.1",
        port=8000,
        reload=True,
    )
