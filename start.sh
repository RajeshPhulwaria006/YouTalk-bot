#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

usage() {
  cat <<'EOF'
YouTalk-bot Docker runner
  ./start.sh                 Build and start PostgreSQL, migrations, API, frontend
  ./start.sh start           Same as above
  ./start.sh stop            Stop containers; preserve database volume
  ./start.sh restart         Restart the stack
  ./start.sh status          Show service status
  ./start.sh logs [service]  Follow logs
  ./start.sh down            Remove containers/network; preserve database volume
  ./start.sh rebuild         Rebuild images and recreate containers
EOF
}

action="${1:-start}"; shift || true
command -v docker >/dev/null || { echo "ERROR: Docker is not installed."; exit 1; }
docker info >/dev/null 2>&1 || { echo "ERROR: Docker daemon is not running or permission is denied."; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "ERROR: Docker Compose plugin is unavailable."; exit 1; }

if [[ ! -f .env ]]; then
  if [[ -f .env.example ]]; then
    cp .env.example .env
    echo "Created .env from .env.example. Set GROQ_API_KEY and JWT_SECRET_KEY, then run ./start.sh again."
    echo "Generate JWT secret: python3 -c 'import secrets; print(secrets.token_urlsafe(48))'"
    exit 1
  fi
  echo "ERROR: .env and .env.example are missing."; exit 1
fi

compose=(docker compose --profile full)
case "$action" in
  start|up)
    "${compose[@]}" up --build -d
    "${compose[@]}" ps
    echo
    echo "Frontend: http://localhost:${FRONTEND_PORT:-5173}"
    echo "API docs: http://localhost:${API_PORT:-8000}/docs"
    echo "Readiness: http://localhost:${API_PORT:-8000}/health/ready"
    echo "Logs: ./start.sh logs"
    ;;
  restart) "${compose[@]}" restart; "${compose[@]}" ps ;;
  stop) "${compose[@]}" stop ;;
  status|ps) "${compose[@]}" ps ;;
  logs) if [[ $# -gt 0 ]]; then "${compose[@]}" logs -f "$@"; else "${compose[@]}" logs -f --tail=150; fi ;;
  down) echo "Removing containers/network; PostgreSQL volume is preserved."; "${compose[@]}" down ;;
  rebuild) "${compose[@]}" up --build -d --force-recreate; "${compose[@]}" ps ;;
  help|-h|--help) usage ;;
  *) usage; exit 2 ;;
esac
