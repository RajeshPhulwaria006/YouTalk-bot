# YouTalk-bot (`chatbot-langgraph`)

A LangGraph-powered conversational AI application with a FastAPI backend, SSE streaming, Groq chat models, and SQLite checkpoint persistence (migrating incrementally toward PostgreSQL persistence and a React frontend).

> **Current status (Phase 2):** Modular LangGraph core, FastAPI backend with versioned REST + SSE streaming endpoints, typed environment configuration, temporary SQLite persistence, Streamlit UI, and unit + integration tests. **Single-user / local-only:** PostgreSQL, authentication, rate limiting, and the React frontend are **not** implemented yet.

## Architecture (Phase 2)

```mermaid
flowchart TD
    CLIENT[HTTP / SSE Client] --> API[FastAPI - api/main.py]
    API --> HEALTH[routes/health.py]
    API --> CONV_R[routes/conversations.py]
    API --> CHAT_R[routes/chat.py]
    CONV_R --> CONV_S[services/conversation_service.py]
    CHAT_R --> CHAT_S[services/chat_service.py]
    CHAT_R --> SSE[stream/sse.py]
    CHAT_S --> CONV_S
    CONV_S --> REPO[SQLiteConversationRepository]
    CHAT_S --> GRAPH[graph/builder.py]
    CONV_S --> GRAPH
    GRAPH --> DB[db_ops.py - SqliteSaver]
    UI[Streamlit UI - main.py] --> WF[workflow.py]
    WF --> GRAPH
```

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

Public `conversation_id` (UUID) is resolved server-side to an internal LangGraph `thread_id` string. Client-supplied `thread_id` fields are rejected.

### SSE Protocol (`POST /api/v1/chat/stream`)

Responses use `Content-Type: text/event-stream` and `Cache-Control: no-cache` with JSON-encoded event frames:

- `event: token` — `{"delta": "<text>"}`
- `event: done` — `{"conversation_id": "<uuid>", "content": "<full text>"}`
- `event: error` — `{"code": "chat_stream_failed", "message": "Unable to generate a response right now. Please try again."}`

Internal exception text, stack traces, SQL, and secrets are never sent to clients.

## Local Setup

### Prerequisites

- Python `>=3.14`
- [`uv`](https://docs.astral.sh/uv/)
- A Groq API key

### 1. Install Dependencies

```bash
uv sync
```

### 2. Configure Environment

```bash
cp .env.example .env
```

| Variable | Required | Default | Description |
|---|---|---|---|
| `GROQ_API_KEY` | Yes | — | Groq API key |
| `LLM_MODEL` | No | `openai/gpt-oss-120b` | Chat model name |
| `LLM_TEMPERATURE` | No | `0.7` | Sampling temperature (`0.0`–`2.0`) |
| `LLM_TIMEOUT_SECONDS` | No | `60.0` | Outbound LLM request timeout |
| `LLM_MAX_RETRIES` | No | `2` | Retries for transient LLM errors |
| `SQLITE_DB_NAME` | No | `chatbot.db` | Temporary local SQLite file under `src/database/` |
| `APP_ENV` | No | `development` | Environment label |
| `CORS_ORIGINS` | No | `["http://localhost:5173","http://127.0.0.1:5173"]` | Allowed frontend origins (JSON list) |
| `MAX_MESSAGE_CHARS` | No | `8000` | Maximum allowed user message length |

### 3. Run Tests

Tests use deterministic fakes and do **not** require a live `GROQ_API_KEY`:

```bash
uv run pytest -v
```

### 4. Run the FastAPI Backend

```bash
uv run uvicorn chatbot_langgraph.api:create_app --factory --reload --port 8000
```

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

Example SSE request:

```bash
CONV_ID=$(curl -s -X POST http://127.0.0.1:8000/api/v1/conversations \
  -H 'Content-Type: application/json' -d '{"title":"Demo"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")

curl -N -X POST http://127.0.0.1:8000/api/v1/chat/stream \
  -H 'Content-Type: application/json' \
  -d "{\"conversation_id\":\"$CONV_ID\",\"message\":\"Hello!\"}"
```

### 5. Run Legacy Streamlit UI

```bash
uv run streamlit run main.py
```

## Extending the Graph with a Tool

1. Implement a LangChain `@tool` with a clear description, schema, input validation, and bounded output.
2. Add unit tests for expected output and error handling.
3. Register it explicitly in `get_default_tool_registry()` inside `src/chatbot_langgraph/graph/tools/registry.py`.
4. `build_chat_graph()` binds registered tools and wires the `tools` node and conditional edge automatically.

## Roadmap

- [x] Phase 0 — Audit and baseline
- [x] Phase 1 — Modular graph core, typed config, lazy initialization, unit tests
- [x] Phase 2 — FastAPI backend, conversation CRUD, SSE streaming, integration tests
- [ ] Phase 3 — PostgreSQL persistence and Alembic migrations
- [ ] Phase 4 — React + TypeScript + Vite frontend
- [ ] Phase 5 — Hardening (auth, ownership, rate limits, structured logging, Docker Compose)
- [ ] Phase 6 — Final documentation and release polish

## Author

**Rajesh Phulwaria** — [@RajeshPhulwaria006](https://github.com/RajeshPhulwaria006)
