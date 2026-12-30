# Development & Operations Guide

## Quick Start (Local SQLite Mode)

```bash
# 1. Install backend dependencies
uv sync

# 2. Configure environment (ensure GROQ_API_KEY is set)
cp .env.example .env

# 3. Run the FastAPI backend (http://127.0.0.1:8000)
uv run youtalk-api

# 4. In a second terminal, run the React frontend (http://127.0.0.1:5173)
cd frontend
cp .env.example .env
npm install
npm run dev
```

## Running with PostgreSQL (Recommended)

```bash
# 1. Start PostgreSQL container
docker compose up -d postgres

# 2. Update .env:
#    PERSISTENCE_BACKEND=postgres
#    DATABASE_URL=postgresql://youtalk:youtalk_local_dev@localhost:5432/youtalk

# 3. Apply Alembic migrations for application tables
uv run alembic upgrade head

# 4. Initialize LangGraph checkpoint tables (explicit, idempotent step)
uv run python -m chatbot_langgraph.database.setup

# 5. Start API and frontend
uv run youtalk-api
cd frontend && npm run dev
```

### Full Backend Stack via Docker Compose

```bash
docker compose --profile full up --build -d
docker compose --profile full exec api uv run --no-sync alembic upgrade head
docker compose --profile full exec api uv run --no-sync python -m chatbot_langgraph.database.setup
```

## Verification Commands

```bash
# Backend unit & integration tests (no live Groq key required)
uv run pytest -v

# Frontend TypeScript check & production bundle
cd frontend && npm run build

# Compose validation
docker compose config --quiet
```

## PostgreSQL Backup & Restore

```bash
# Backup (replace credentials/database as needed)
docker compose exec -T postgres pg_dump -U youtalk -d youtalk -Fc > backup_youtalk.dump

# Restore into a target database
docker compose exec -T postgres pg_restore -U youtalk -d youtalk --clean --if-exists < backup_youtalk.dump
```

Retention note: deleting a conversation via `DELETE /api/v1/conversations/{id}` removes its metadata row from `conversations`. Underlying LangGraph checkpoint rows should be pruned under a documented retention policy before public multi-user deployment.

## Production-Readiness Checklist (Before Public Deployment)

- [ ] Add authentication and enforce server-side ownership checks on every conversation/chat route.
- [ ] Replace in-memory rate limiting with a reverse-proxy or shared-store limiter (e.g., nginx/Caddy/Cloudflare/Redis).
- [ ] Set `APP_ENV=production` and restrict `CORS_ORIGINS` to exact HTTPS origins.
- [ ] Move secrets to a secret manager and rotate credentials regularly.
- [ ] Configure automated PostgreSQL backups, restore drills, and log/metric shipping.
- [ ] Add end-to-end tests against a live staging PostgreSQL instance.
