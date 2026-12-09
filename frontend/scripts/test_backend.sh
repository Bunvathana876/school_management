#!/usr/bin/env bash
# Run the original SMS_Thesis_V2 regression suite WITHOUT writing anything into
# that read-only folder: no __pycache__/.pyc (incl. pytest assertion rewrites),
# no .pytest_cache. Always use this instead of calling pytest there directly.
set -euo pipefail
FRONTEND="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONDONTWRITEBYTECODE=1
export SMS_TEST_PG_BIN="${SMS_TEST_PG_BIN:-/opt/homebrew/opt/postgresql@18/bin}"
cd "$FRONTEND/../SMS_Thesis_V2"
exec "$FRONTEND/.venv/bin/python" -B -m pytest -q -p no:cacheprovider "$@"
