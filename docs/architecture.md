# Architecture

`YouTalk-bot` is structured as a modular monolith with explicit boundaries between HTTP transport, business logic, LangGraph orchestration, persistence, and the React UI.

```mermaid
flowchart TD
    UI["React + TypeScript + Vite (frontend/)"] --> API["FastAPI (api/)"]
    API --> MW["Middleware: Request ID & Rate Limit"]
    MW --> ROUTES["Routes: health, conversations, chat"]
    ROUTES --> SVC["Services: ConversationService, ChatService"]
    ROUTES --> SSE["SSE Formatter (stream/sse.py)"]
    SVC --> GRAPH["LangGraph Builder (graph/)"]
    SVC --> REPO["ConversationRepository (SQLAlchemy / SQLite)"]
    GRAPH --> CP["Checkpointer (PostgresSaver / SqliteSaver)"]
```

## Layer Responsibilities

- **API (`src/chatbot_langgraph/api/`):** FastAPI app factory, lifespan resource ownership, Pydantic request/response schemas, CORS policy, correlation IDs, per-client rate limiting, and SSE framing.
- **Services (`src/chatbot_langgraph/services/`):** Application use cases independent of HTTP transport. Resolves public `conversation_id` (UUID) to internal LangGraph `thread_id` (string).
- **Graph (`src/chatbot_langgraph/graph/`):** State (`ChatState` with `add_messages` reducer), prompts, Groq model factory, explicit `ToolRegistry`, single-responsibility nodes, routing functions, and centralized `build_chat_graph()`.
- **Database (`src/chatbot_langgraph/database/`):** SQLAlchemy 2.x ORM models (`conversations`), Alembic migrations (`migrations/`), `psycopg_pool.ConnectionPool`, and `PostgresSaver` integration.
- **Frontend (`frontend/`):** Presentation, typed REST client (`api/client.ts`), incremental SSE parser (`api/sse.ts`), safe Markdown rendering (`react-markdown` + `remark-gfm`), dark/light theme, and collapsible responsive sidebar.

## Extending LangGraph with a New Tool

1. Create a tool function using `@tool` with a Pydantic/typed input schema and clear description stating when to use and not use it.
2. Validate inputs and bound outputs; handle errors safely without returning secrets or raw tracebacks.
3. Add deterministic unit tests in `tests/unit/`.
4. Register the tool explicitly in `get_default_tool_registry()` inside `src/chatbot_langgraph/graph/tools/registry.py`.
5. `build_chat_graph()` binds registered tools and wires the `ToolNode` and conditional routing edge automatically.

## Security & Privacy Notes

- No provider secrets ever enter frontend `VITE_*` variables.
- Request access logs emit `method`, `path`, `status`, `duration_ms`, and `request_id` only — never secrets or message contents.
- Unhandled errors and stream failures return safe, generic messages to clients.
- `APP_ENV=production` rejects wildcard `CORS_ORIGINS=["*"]`.
- **Not yet implemented for multi-user public deployment:** authentication, server-side user ownership checks (IDOR protection), distributed rate limiting, and end-to-end provider cancellation propagation.
