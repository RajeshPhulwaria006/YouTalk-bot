# YouTalk-bot (`chatbot-langgraph`)

A LangGraph-powered conversational AI application with a FastAPI backend, SSE streaming, Groq chat models, and PostgreSQL persistence (with an explicit local SQLite option for development/tests).

> **Current status (Phase 5 — hardened local/single-user prototype):** Modular LangGraph core, FastAPI backend with versioned REST + SSE streaming endpoints, correlation IDs & structured access logs, single-process rate limiting, production CORS guard, PostgreSQL checkpoint + SQLAlchemy/Alembic persistence, `Dockerfile` + `docker-compose.yml`, React + TypeScript + Vite frontend (`frontend/`) with collapsible sidebar, and unit + integration tests. **Not yet production-ready for public multi-user traffic:** authentication/ownership checks and distributed rate limiting remain future work (see [docs/development.md](docs/development.md)).

## Architecture (Phase 3)

```mermaid
flowchart TD
    CLIENT[HTTP / SSE Client] --> API[FastAPI - api/main.py]
    API --> HEALTH[routes/health.py]
    API --> CONV_R[routes/conversations.py]
    API --> CHAT_R[routes/chat.py]
    CONV_R --> CONV_S[services/conversation_service.py]
    CHAT_R --> CHAT_S[services/chat_service.py]
    CHAT_R --> SSE[stream/sse.py]
    CONV_S --> REPO["Repository (SQLAlchemy / PostgreSQL or local SQLite)"]
    CHAT_S --> GRAPH[graph/builder.py]
    CONV_S --> GRAPH
    GRAPH --> CP["Checkpointer (PostgresSaver or local SqliteSaver)"]
```

### Persistence Design

- **Explicit backend selection:** Set `PERSISTENCE_BACKEND=postgres` with `DATABASE_URL` to use PostgreSQL. The API fails fast if `DATABASE_URL` is missing and never silently falls back to SQLite.
- **Application metadata (`conversations` table):** Managed by **SQLAlchemy 2.x** and **Alembic** migrations (`migrations/versions/0001_create_conversations.py`).
- **LangGraph checkpoints:** Managed by the official `langgraph-checkpoint-postgres` (`PostgresSaver`) using a `psycopg_pool.ConnectionPool` (`autocommit=True`, `prepare_threshold=0`).
- **Controlled schema initialization:** Checkpoint tables are initialized via an explicit CLI command (`python -m chatbot_langgraph.database.setup`), never on every request.
- **Existing SQLite data:** Switching `PERSISTENCE_BACKEND` to `postgres` starts fresh in PostgreSQL. Any existing local `src/database/chatbot.db` is left untouched as a backup.

### API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health/live` | Process liveness check (no external dependencies) |
| `GET` | `/health/ready` | Readiness check for graph and database (no credentials exposed) |
| `POST` | `/api/v1/conversations` | Create a conversation and return its UUID |
| `GET` | `/api/v1/conversations` | List conversations ordered by `updated_at` descending |
| `GET` | `/api/v1/conversations/{id}` | Fetch conversation metadata and message history |
| `PATCH` | `/api/v1/conversations/{id}` | Rename a conversation |
| `DELETE` | `/api/v1/conversations/{id}` | Delete conversation metadata |
| `POST` | `/api/v1/chat` | Non-streaming chat turn |
| `POST` | `/api/v1/chat/stream` | Streaming chat turn via Server-Sent Events (SSE) |

Public `conversation_id` (UUID) is resolved server-side to an internal LangGraph `thread_id` string.

### SSE Protocol (`POST /api/v1/chat/stream`)

Responses use `Content-Type: text/event-stream` and `Cache-Control: no-cache` with JSON-encoded event frames:

- `event: token` — `{"delta": "<text>"}`
- `event: done` — `{"conversation_id": "<uuid>", "content": "<full text>"}`
- `event: error` — `{"code": "chat_stream_failed", "message": "Unable to generate a response right now. Please try again."}`

## Local Setup

### Prerequisites

- Python `>=3.14`
- [`uv`](https://docs.astral.sh/uv/)
- Docker (for local PostgreSQL via `docker-compose.yml`)
- A Groq API key

### 1. Install Dependencies

```bash
uv sync
```

### 2. Configure Environment

```bash
cp .env.example .env
```

For PostgreSQL mode, set:

```env
PERSISTENCE_BACKEND=postgres
DATABASE_URL=postgresql://youtalk:youtalk_local_dev@localhost:5432/youtalk
```

| Variable | Required | Default | Description |
|---|---|---|---|
| `GROQ_API_KEY` | Yes | — | Groq API key |
| `LLM_MODEL` | No | `openai/gpt-oss-120b` | Chat model name |
| `LLM_TEMPERATURE` | No | `0.7` | Sampling temperature (`0.0`–`2.0`) |
| `LLM_TIMEOUT_SECONDS` | No | `60.0` | Outbound LLM request timeout |
| `LLM_MAX_RETRIES` | No | `2` | Retries for transient LLM errors |
| `PERSISTENCE_BACKEND` | No | `sqlite` | `sqlite` or `postgres` |
| `DATABASE_URL` | If `postgres` | — | PostgreSQL connection URL |
| `DB_POOL_MIN_SIZE` | No | `1` | Minimum checkpointer pool connections |
| `DB_POOL_MAX_SIZE` | No | `10` | Maximum checkpointer pool connections |
| `SQLITE_DB_NAME` | No | `chatbot.db` | Local SQLite filename under `src/database/` |
| `APP_ENV` | No | `development` | Environment label |
| `CORS_ORIGINS` | No | `["http://localhost:5173","http://127.0.0.1:5173"]` | Allowed frontend origins |
| `MAX_MESSAGE_CHARS` | No | `8000` | Maximum allowed user message length |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | No | `60` | Per-client chat requests/min (`0` disables) |

### 3. Start PostgreSQL & Run Migrations

```bash
docker compose up -d postgres
uv run alembic upgrade head
uv run python -m chatbot_langgraph.database.setup
```

### 4. Run Tests

Tests use deterministic fakes and do **not** require a live `GROQ_API_KEY` or running PostgreSQL:

```bash
uv run pytest -v
```

### 5. Run the FastAPI Backend

```bash
uv run youtalk-api
# or equivalently:
uv run uvicorn chatbot_langgraph.api:create_app --factory --reload --port 8000
```

Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`.

### 6. Run the React Frontend

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. During development, Vite proxies `/api` and `/health` to `http://127.0.0.1:8000` (or set `VITE_API_BASE_URL` in `frontend/.env`). Never place provider API keys or database credentials in `VITE_*` variables.

## Extending the Graph with a Tool

1. Implement a LangChain `@tool` with a clear description, schema, input validation, and bounded output.
2. Add unit tests for expected output and error handling.
3. Register it explicitly in `get_default_tool_registry()` inside `src/chatbot_langgraph/graph/tools/registry.py`.
4. `build_chat_graph()` binds registered tools and wires the `tools` node and conditional edge automatically.

## Roadmap

- [x] Phase 0 — Audit and baseline
- [x] Phase 1 — Modular graph core, typed config, lazy initialization, unit tests
- [x] Phase 2 — FastAPI backend, conversation CRUD, SSE streaming, integration tests
- [x] Phase 3 — PostgreSQL persistence (`PostgresSaver` + SQLAlchemy + Alembic + Compose)
- [x] Phase 4 — React + TypeScript + Vite frontend (`frontend/`)
- [x] Phase 5 — Hardening (correlation IDs, structured logs, rate limit, CORS guard, `Dockerfile`, Compose profile, docs)
- [ ] Phase 6 — Final documentation and release polish

## Documentation

- [PostgreSQL Setup Guide (Users, Chats & Checkpoints)](docs/postgres-setup.md)
- [Architecture & Tool Extension Guide](docs/architecture.md)
- [Development, Backup/Restore & Production Checklist](docs/development.md)

## Author

**Rajesh Phulwaria** — [@RajeshPhulwaria006](https://github.com/RajeshPhulwaria006)
