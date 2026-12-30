# PostgreSQL Setup Guide (Users, Chats & Persistent LangGraph Workflows)

This short guide walks you through running `YouTalk-bot` with PostgreSQL storing:
1. **`users`** — account profiles & salted `scrypt` password hashes (managed by Alembic)
2. **`conversations`** — chat metadata linked to `owner_id -> users.id` (managed by Alembic)
3. **LangGraph checkpoint tables** (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`) — full persistent message history per `thread_id` (managed by `PostgresSaver.setup()`)

---

## Step 1 — Start PostgreSQL

```bash
docker compose up -d postgres
docker compose ps
```

Wait until `youtalk-postgres` shows `(healthy)`.

## Step 2 — Configure `.env`

Generate a strong JWT signing secret (at least 32 characters):

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Update `.env` in the repository root:

```env
GROQ_API_KEY=your_groq_api_key_here

PERSISTENCE_BACKEND=postgres
DATABASE_URL=postgresql://youtalk:youtalk_local_dev@localhost:5432/youtalk

JWT_SECRET_KEY=paste_your_generated_secret_here
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

## Step 3 — Create Tables (Migrations + Checkpointer Setup)

```bash
# 1. Create `users` and `conversations` tables with ownership FK & indexes
uv run alembic upgrade head

# 2. Create LangGraph checkpoint tables (safe & idempotent)
uv run python -m chatbot_langgraph.database.setup
```

## Step 4 — Verify Tables in PostgreSQL

```bash
docker compose exec postgres psql -U youtalk -d youtalk -c "\dt"
```

You should see: `alembic_version`, `users`, `conversations`, `checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`.

## Step 5 — Run the App

```bash
# Terminal 1 — FastAPI backend (http://127.0.0.1:8000)
uv run youtalk-api

# Terminal 2 — React frontend (http://127.0.0.1:5173)
cd frontend && npm run dev
```

Open `http://127.0.0.1:5173`, create an account, and start chatting — every user only sees their own conversations, and all chat state persists across browser refreshes and server restarts.

## Backup & Restore

```bash
# Backup
docker compose exec -T postgres pg_dump -U youtalk -d youtalk -Fc > youtalk_backup.dump

# Restore
docker compose exec -T postgres pg_restore -U youtalk -d youtalk --clean --if-exists < youtalk_backup.dump
```
