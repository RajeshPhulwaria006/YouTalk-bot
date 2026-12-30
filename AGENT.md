# AGENT.md — Project Instructions and Guardrails

## 1. Project purpose

This repository contains `chatbot_langgraph`, a LangGraph-powered conversational AI application. It currently includes a Streamlit interface, a LangGraph workflow, a Groq-backed chat model, and SQLite checkpoint persistence. The project is evolving toward a maintainable application with a FastAPI backend, a modern frontend, and PostgreSQL persistence.

These instructions apply to every coding agent and automated contributor working in this repository.

## 2. Mandatory working rules

1. **Inspect before editing.** Read the relevant source, configuration, tests, and Git status before changing anything.
2. **Preserve existing behavior.** Prefer small, incremental refactors over a rewrite. Keep the Streamlit UI usable until a replacement is verified or removal is explicitly requested.
3. **Do not guess repository facts.** Verify dependency versions, APIs, paths, and current structure in the checkout.
4. **Protect user changes.** Never reset the branch, discard unrelated changes, or overwrite user work.
5. **No destructive operations without approval.** Do not drop databases, erase conversations/checkpoints, overwrite user data, or perform lossy migrations without explicit approval.
6. **Verify before claiming.** Only report tests, builds, or runtime checks as successful if they were actually run.
7. **Keep documentation honest.** Distinguish implemented behavior from planned features. Never claim production readiness without evidence.
8. **Explain changes.** Finish each task with files changed, verification performed, required setup, limitations, and a sensible next step.

## 3. Current architecture: verify against code

The known repository baseline has included:

- `main.py`: Streamlit UI.
- `src/chatbot_langgraph/workflow.py`: LangGraph state, Groq model, graph construction, and SQLite checkpointer initialization.
- `src/chatbot_langgraph/db_ops.py`: SQLite connection/path helper and thread lookup.
- `pyproject.toml`: `uv`-managed Python dependencies including LangChain/LangGraph, Groq, and Streamlit.

A prior local checkout encountered `sqlite3.OperationalError: unable to open database file`. Re-check the current implementation and actual runtime path before deciding the cause. Do not assume the remote repository and a user's local checkout are identical.

## 4. Architecture boundaries

Keep a clear separation of concerns:

- **API:** HTTP routing, request/response schemas, status codes, auth dependencies, streaming protocol.
- **Services:** use cases such as creating conversations and submitting messages.
- **Graph:** state, nodes, tools, routing, subgraphs, graph builder.
- **Persistence:** connection lifecycle, checkpointer, ORM models, repositories, migrations.
- **Frontend:** presentation and API interaction only; never provider secrets.
- **Configuration:** validated environment-driven settings.
- **Tests:** deterministic unit and integration tests.

Prefer a modular monolith. Do not add microservices, Kubernetes, Redis, queues, or other infrastructure without a concrete requirement.

## 5. LangGraph extensibility rules

### State
- Keep state definitions in a focused module.
- Document each state field's purpose, type, and reducer/merge behavior.
- Use LangGraph-supported reducers intentionally; do not assume list fields append automatically.
- Do not place API keys, DB sessions, credentials, full request objects, or large binary data in graph state.
- Keep state small and serializable where possible because checkpoints persist it.

### Nodes and routing
- Each node should have one clear responsibility and testable behavior.
- Keep domain logic in small functions/services rather than a giant graph file.
- Keep conditional routing functions separate from node implementations.
- Use explicit route labels and define fallback behavior.
- Use subgraphs for cohesive workflows with clear input/output contracts.
- Add tests for important routes and transitions.

### Tools
- Keep tool implementations in a dedicated `graph/tools/` area, grouped by domain when appropriate.
- Use explicit schemas and useful descriptions.
- Validate tool inputs independently of model instructions.
- Apply timeouts, bounded output sizes, and safe error handling.
- Treat tool outputs and retrieved content as untrusted data.
- Prefer read-only, least-privilege tools. External writes, sending messages, code execution, or actions with financial cost require explicit authorization and safeguards.
- Never create an unrestricted shell, filesystem, or network tool.
- Keep tool definitions separate from graph wiring. Prefer a small explicit registry over hidden filesystem scanning or magic imports.
- A new tool should normally require: implementation, schema/description, registration, tests, and any necessary routing/authorization.
- Do not expose secrets or raw internal exceptions in tool results.

### Graph builder
- Centralize graph assembly in one clearly named builder module.
- Keep graph construction separate from HTTP routes and frontend code.
- Compile the graph only after required resources/checkpointer are initialized.
- Add a smoke test that compiles and exercises a basic graph path.

## 6. FastAPI and lifecycle

- Use Pydantic request/response models and validate user input.
- Prefer an application factory or a clear app entry point.
- Use FastAPI lifespan management for long-lived resources such as DB pools, checkpointers, and compiled graphs.
- Avoid database connections, network calls, and expensive initialization as accidental module-import side effects.
- Keep routes thin; delegate use cases to services.
- Return consistent, safe error responses. Do not return stack traces, SQL, filesystem paths, provider internals, or secrets.
- Version public endpoints (for example, `/api/v1/...`).
- Implement liveness and readiness separately; readiness may check required dependencies without revealing credentials.

## 7. Streaming contract

If implementing browser chat streaming, prefer Server-Sent Events (SSE) unless requirements justify another protocol.

- Define and document event types such as `token`, `done`, and `error`.
- Frame every event correctly and JSON-encode payloads.
- Set the correct event-stream content type and cache behavior.
- Handle provider errors, graph errors, timeouts, empty responses, and client disconnects.
- Send safe user-facing errors only.
- Prefer async graph/model APIs when supported by the installed versions.
- Do not persist every token as a separate message.
- Test event framing and terminal events.
- Do not claim cancellation works end to end unless it is implemented and tested across the browser, API, graph, and model call.

## 8. Persistence and migrations

- PostgreSQL is the target for durable app metadata and LangGraph checkpoints.
- Verify the supported `langgraph-checkpoint-postgres` and Psycopg APIs for the project's pinned versions before implementation.
- Use the official PostgreSQL checkpointer integration rather than inventing a custom checkpoint schema.
- Initialize checkpointer schema/setup explicitly and safely.
- Use SQLAlchemy/Alembic for application-owned tables if adopted; do not create competing migration systems.
- Keep conversation metadata separate from LangGraph's internal checkpoint tables.
- Use parameterized queries/ORM methods, transactions, constraints, and appropriate indexes.
- Use stable string `thread_id` values. Public conversation IDs and internal graph thread IDs may be separate; map them on the server.
- Verify conversation ownership before reading or changing graph state in any multi-user deployment.
- A connection-string change does not migrate SQLite data. Plan and validate any required export/import.
- Do not silently discard existing conversations. Ask before a lossy migration.
- Document backup, restore, and retention expectations before claiming production readiness.

## 9. Security and privacy

- Keep secrets in environment variables or a secret manager.
- Commit only placeholders in `.env.example`; never commit `.env`, tokens, real database URLs, or private user data.
- Never expose `GROQ_API_KEY` or database credentials to frontend code or `VITE_*` variables.
- Validate message size and request shape; use timeouts and rate limits before public exposure.
- Configure CORS for known frontend origins. Avoid wildcard origins with credentials.
- Add authentication and server-side authorization before multi-user deployment.
- Do not trust a client-supplied user ID or `thread_id` as proof of access.
- Prevent insecure direct object reference (IDOR) vulnerabilities.
- Treat model responses, tool results, and retrieved documents as untrusted.
- Do not log secrets or full private conversations by default.
- Never return internal stack traces to users.
- Do not add tools that can modify external systems without explicit permissions and safeguards.

## 10. Dependencies and code style

- Respect the repository's `uv` workflow; keep `pyproject.toml` and `uv.lock` in sync when dependencies change.
- Check Python-version compatibility before adding dependencies. Do not change `requires-python` casually.
- Verify the installed version's APIs rather than relying on memory or outdated examples.
- Avoid unnecessary dependencies, circular imports, giant modules, and hidden side effects.
- Add type hints to public functions and use clear names.
- Use comments for intent and non-obvious constraints, not to narrate obvious code.
- Keep formatting consistent with the repository.
- Add a tool/library only when it materially improves the solution.

## 11. Frontend rules

If the frontend is migrated to React + TypeScript + Vite:

- Keep API calls and SSE parsing separate from UI components.
- Do not put provider secrets in frontend code.
- Render Markdown safely; do not render untrusted model output as raw HTML.
- Provide loading, empty, error, streaming, and retry states.
- Ensure keyboard and basic accessibility behavior.
- Keep responsive behavior in scope.
- Keep the Streamlit version until the new UI has been verified or removal is approved.

## 12. Testing expectations

Tests should be deterministic and should not require a live Groq key by default.

As relevant to each change, test:

- Graph compilation and a basic execution path using a mocked model.
- State/reducer behavior and conditional routing.
- Tool input validation, bounded output, and error behavior.
- API request validation and error responses.
- SSE framing and `done`/`error` events.
- Conversation persistence across graph re-instantiation/restart.
- Ownership isolation when authentication exists.
- Migrations from an empty database.
- Health endpoints and readiness behavior.

Use mocks/fakes or dependency injection for external providers. Mark live integration tests clearly. Run targeted tests first, then broader tests when feasible.

## 13. Environment and local setup

- Keep `.env.example` current and free of real secrets.
- Document required variables, migrations, database setup, test commands, and run commands in `README.md`.
- Prefer Docker Compose for a reproducible local PostgreSQL setup when it is useful.
- Ensure `.gitignore` excludes `.env` files (except `.env.example`), local DB files, virtual environments, caches, logs, build output, and generated artifacts.
- Do not imply local development setup is equivalent to production deployment.

## 14. Change workflow

For every meaningful task:

1. Inspect the relevant files and Git status.
2. State a short plan before broad or risky changes.
3. Make the smallest coherent change.
4. Add/update tests and docs.
5. Run targeted tests and checks.
6. Review the diff for accidental edits, secrets, and stale docs.
7. Report what changed and what remains.

If a choice risks data loss, security exposure, major dependency changes, or a difficult-to-reverse architecture decision, ask one focused question first. Otherwise use a conservative, reversible default and document it.

## 15. Completion report template

Use this format in the final response:

- **Implemented:** behavior actually added or changed.
- **Files changed:** paths and purpose.
- **Verification:** exact commands run and their results.
- **Setup/migration:** commands or environment updates the user must perform.
- **Limitations:** important gaps and what is not yet production-ready.
- **Next step:** one logical next action.

## 16. Production-readiness honesty

The following are not optional before public multi-user deployment:

- Authentication and server-side ownership checks.
- Secret management and correct CORS policy.
- Input limits, timeouts, and rate limiting.
- Safe error handling and structured logs.
- Database migration and backup/restore strategy.
- Tests for persistence and isolation.
- Deployment configuration and health checks.

Do not call the project production-ready merely because FastAPI starts or PostgreSQL connects. State exactly which protections and operational checks are implemented.
