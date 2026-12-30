# YouTalk-bot (`chatbot-langgraph`)

A LangGraph-powered conversational AI application backed by Groq chat models and SQLite checkpoint persistence (currently migrating incrementally toward a FastAPI backend, PostgreSQL persistence, and a React frontend).

> **Current status (Phase 1):** Modular LangGraph core, typed environment configuration, lazy runtime initialization, Streamlit UI, and unit tests. FastAPI, PostgreSQL, authentication, and the React frontend are **not** implemented yet.

## Architecture (Phase 1)

```mermaid
flowchart TD
    UI[Streamlit UI - main.py] --> WF[workflow.py - create_sqlite_chatbot]
    WF --> CFG[config.py - Settings]
    WF --> DB[db_ops.py - SqliteSaver]
    WF --> GB[graph/builder.py - build_chat_graph]
    GB --> NODE[graph/nodes/chat.py]
    GB --> ROUTE[graph/routing.py]
    GB --> TOOLS[graph/tools/registry.py]
    GB --> MODEL[graph/model.py - ChatGroq]
```

### Key Modules

- `src/chatbot_langgraph/config.py` — Typed Pydantic `Settings` loaded from environment / `.env` with `SecretStr` handling for `GROQ_API_KEY`.
- `src/chatbot_langgraph/graph/state.py` — `ChatState` (`messages` with LangGraph `add_messages` reducer) and `normalize_thread_id()`.
- `src/chatbot_langgraph/graph/prompts.py` — Default system prompt and idempotent `apply_system_prompt()` helper.
- `src/chatbot_langgraph/graph/model.py` — `build_chat_model()` factory for `ChatGroq`.
- `src/chatbot_langgraph/graph/tools/registry.py` — Explicit `ToolRegistry` (no dynamic filesystem scanning).
- `src/chatbot_langgraph/graph/nodes/chat.py` — Single-responsibility chat node factory.
- `src/chatbot_langgraph/graph/routing.py` — Conditional routing helper (`route_after_chat`).
- `src/chatbot_langgraph/graph/builder.py` — Centralized `build_chat_graph()` supporting `START -> chat_node -> END` and tool-calling loops when tools are registered.
- `src/chatbot_langgraph/db_ops.py` — Local SQLite checkpointer helper under `src/database/` with string-normalized thread IDs.
- `src/chatbot_langgraph/workflow.py` — Explicit `create_sqlite_chatbot()` factory and lazy compatibility exports (`chatbot`, `threads`).
- `main.py` — Streamlit UI with `@st.cache_resource` runtime caching and string `thread_id` normalization.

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

Copy `.env.example` to `.env` and fill in your key (never commit `.env`):

```bash
cp .env.example .env
```

Variables:

| Variable | Required | Default | Description |
|---|---|---|---|
| `GROQ_API_KEY` | Yes | — | Groq API key |
| `LLM_MODEL` | No | `openai/gpt-oss-120b` | Chat model name |
| `LLM_TEMPERATURE` | No | `0.7` | Sampling temperature (`0.0`–`2.0`) |
| `LLM_TIMEOUT_SECONDS` | No | `60.0` | Outbound LLM request timeout |
| `LLM_MAX_RETRIES` | No | `2` | Retries for transient LLM errors |
| `SQLITE_DB_NAME` | No | `chatbot.db` | SQLite file under `src/database/` |

### 3. Run Tests

Tests use deterministic fakes and do **not** require a live `GROQ_API_KEY`:

```bash
uv run pytest -v
```

### 4. Run Streamlit UI

```bash
uv run streamlit run main.py
```

## Extending the Graph with a Tool

1. Implement a LangChain `@tool` with a clear description, schema, input validation, and bounded output.
2. Add unit tests for the tool's expected output and error handling.
3. Register it explicitly in `get_default_tool_registry()` inside `src/chatbot_langgraph/graph/tools/registry.py`.
4. `build_chat_graph()` automatically binds registered tools and wires the `tools` node and conditional edge.

## Roadmap

- [x] Phase 0 — Audit and baseline
- [x] Phase 1 — Modular graph core, typed config, lazy initialization, unit tests
- [ ] Phase 2 — FastAPI backend and SSE streaming
- [ ] Phase 3 — PostgreSQL persistence and migrations
- [ ] Phase 4 — React + TypeScript + Vite frontend
- [ ] Phase 5 — Hardening (auth, CORS, rate limits, Docker Compose, observability)
- [ ] Phase 6 — Final documentation and release polish

## Author

**Rajesh Phulwaria** — [@RajeshPhulwaria006](https://github.com/RajeshPhulwaria006)
