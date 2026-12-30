# Deployment Guide

This guide deploys the full `YouTalk-bot` stack using [`docker-compose.prod.yml`](../docker-compose.prod.yml):

- **`postgres`** — PostgreSQL 17 (private Docker network only, persistent volume `youtalk_pgdata`)
- **`migrate`** — one-shot job that runs `alembic upgrade head` and `python -m chatbot_langgraph.database.setup`
- **`api`** — FastAPI + LangGraph backend running as non-root `appuser`
- **`web`** — React production build served by Nginx, reverse-proxying `/api/` (with SSE buffering disabled) and `/health/` to `api:8000`

---

## 1. Prerequisites

- Linux server (or VM) with Docker Engine + Docker Compose v2 plugin
- A Groq API key
- A domain name pointing to your server (recommended for HTTPS via Caddy/Nginx/Cloudflare)

## 2. Clone & Configure Environment

```bash
git clone https://github.com/RajeshPhulwaria006/YouTalk-bot.git
cd YouTalk-bot

cp .env.production.example .env
chmod 600 .env
```

Generate strong secrets:

```bash
# JWT_SECRET_KEY (min 32 chars)
python3 -c "import secrets; print(secrets.token_urlsafe(48))"

# POSTGRES_PASSWORD
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
```

Edit `.env` and fill in:

- `POSTGRES_PASSWORD`
- `GROQ_API_KEY`
- `JWT_SECRET_KEY`
- `CORS_ORIGINS` (e.g. `["https://chat.yourdomain.com"]` — wildcard `"*"` is rejected when `APP_ENV=production`)

## 3. Build & Deploy

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

Startup order is automatic: `postgres` (healthy) → `migrate` (exits 0) → `api` (healthy) → `web`.

## 4. Verify Deployment

```bash
# Check container statuses
docker compose -f docker-compose.prod.yml ps

# Check migration logs
docker compose -f docker-compose.prod.yml logs migrate

# Verify liveness & readiness (replace localhost with your domain)
curl -fsS http://localhost/health/live
curl -fsS http://localhost/health/ready
```

Expected readiness response:

```json
{"status":"ok","checks":{"graph":"ok","database":"ok"}}
```

Verify tables in PostgreSQL:

```bash
docker compose -f docker-compose.prod.yml exec postgres \
  psql -U youtalk -d youtalk -c "\dt"
```

## 5. Put HTTPS in Front of `web`

Expose `WEB_PORT=8080` bound locally or behind a TLS-terminating reverse proxy such as **Caddy**:

```caddyfile
chat.yourdomain.com {
    reverse_proxy 127.0.0.1:8080 {
        flush_interval -1
    }
}
```

`flush_interval -1` ensures Server-Sent Events (SSE) stream immediately without buffering.

## 6. Updating / Redeploying Safely

```bash
# 1. Back up PostgreSQL first
docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_dump -U youtalk -d youtalk -Fc > "backup_$(date +%Y%m%d_%H%M%S).dump"

# 2. Pull latest code and rebuild
git pull origin main
docker compose -f docker-compose.prod.yml up -d --build

# 3. Verify health
curl -fsS http://localhost/health/ready
```

## 7. Backup & Restore

```bash
# Backup
docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_dump -U youtalk -d youtalk -Fc > youtalk_backup.dump

# Restore (destructive to current DB contents!)
docker compose -f docker-compose.prod.yml exec -T postgres \
  pg_restore -U youtalk -d youtalk --clean --if-exists < youtalk_backup.dump
```

## 8. View Logs & Stop Stack

```bash
# Follow API logs
docker compose -f docker-compose.prod.yml logs -f api

# Stop containers (preserves database volume)
docker compose -f docker-compose.prod.yml down
```

## 9. Honest Operational Notes Before Public Scale

- **Token storage:** JWTs are currently stored in browser `localStorage` for simplicity; consider moving to `HttpOnly; Secure; SameSite=Lax` cookies + CSRF protection for high-sensitivity deployments.
- **Rate limiting:** The built-in limiter is in-memory per API process; add edge/proxy rate limiting (e.g., Cloudflare, Caddy, Nginx `limit_req`, or Redis) before scaling to multiple API replicas.
- **Backups & monitoring:** Schedule automated off-host `pg_dump` backups, test restores periodically, and ship container logs/alerts to your monitoring stack.
- **End-to-end cancellation:** Stopping a stream aborts the client connection; upstream Groq request cancellation propagation is future work.
