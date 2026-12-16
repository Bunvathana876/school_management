#!/usr/bin/env bash
# Start PostgreSQL (local demo), Flask backend (127.0.0.1:5001), and Next.js (127.0.0.1:3100)
# in a single terminal. Press Ctrl+C to stop both web servers cleanly.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VENV_PY="$ROOT/frontend/.venv/bin/python"

if [ ! -x "$VENV_PY" ]; then
  echo "Missing frontend/.venv. Run the setup steps in README.md first." >&2
  exit 1
fi

if [ ! -d "$ROOT/frontend/web/node_modules" ]; then
  echo "Missing frontend/web/node_modules. Run 'cd frontend/web && npm ci' first." >&2
  exit 1
fi

echo "Ensuring local PostgreSQL demo cluster is running..."
(cd "$ROOT/frontend" && "$VENV_PY" -B scripts/local_db.py start >/dev/null 2>&1 || true)

FLASK_PID=""
NEXT_PID=""
cleanup() {
  echo ""
  echo "Stopping Flask and Next.js..."
  [ -n "$NEXT_PID" ] && kill "$NEXT_PID" 2>/dev/null || true
  [ -n "$FLASK_PID" ] && kill "$FLASK_PID" 2>/dev/null || true
  wait "$NEXT_PID" "$FLASK_PID" 2>/dev/null || true
}
trap cleanup INT TERM EXIT

echo "Starting Flask backend on http://127.0.0.1:5001 ..."
(cd "$ROOT/frontend" && exec "$VENV_PY" -B run.py) &
FLASK_PID=$!

echo "Starting Next.js frontend on http://127.0.0.1:3100 ..."
(cd "$ROOT/frontend/web" && exec npm run dev) &
NEXT_PID=$!

echo "App ready at http://127.0.0.1:3100 (press Ctrl+C to stop)."
wait
