#!/usr/bin/env bash
# End-to-end verification of the unified production Docker stack over HTTPS
# plus a PostgreSQL 18 backup and clean-database restore drill.
#
# Uses an isolated temporary directory, ephemeral secrets, self-signed TLS
# certificate for sms-verify.localhost, and a unique Docker Compose project
# name. Never writes credentials into the repository and cleans everything up
# on exit.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VENV_PY="$ROOT/frontend/.venv/bin/python"
HOST="sms-verify.localhost"
HTTP_PORT="${SMS_VERIFY_HTTP_PORT:-80}"
HTTPS_PORT="${SMS_VERIFY_HTTPS_PORT:-443}"
PROJECT="sms-verify-$$"

for cmd in docker openssl curl; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "Missing required tool: $cmd" >&2; exit 1; }
done
[ -x "$VENV_PY" ] || { echo "Missing $VENV_PY. Set up frontend/.venv first." >&2; exit 1; }
[ -d "$ROOT/frontend/web/node_modules" ] || { echo "Missing frontend/web/node_modules." >&2; exit 1; }

TMP="$(mktemp -d)"
chmod 0700 "$TMP"
mkdir -m 0700 "$TMP/secrets" "$TMP/tls" "$TMP/backups"

dc() {
  docker compose \
    --project-name "$PROJECT" \
    --env-file "$TMP/verify.env" \
    -f "$ROOT/docker-compose.yml" \
    -f "$TMP/override.yml" \
    "$@"
}

cleanup() {
  local rc=$?
  set +e
  echo ""
  echo "Cleaning up ephemeral verification stack ($PROJECT)..."
  dc --profile operations down -v --remove-orphans >/dev/null 2>&1
  rm -rf "$TMP"
  exit "$rc"
}
trap cleanup EXIT INT TERM

echo "1/8 Generating ephemeral TLS cert and secrets..."
openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
  -keyout "$TMP/tls/privkey.pem" \
  -out "$TMP/tls/fullchain.pem" \
  -subj "/CN=${HOST}" \
  -addext "subjectAltName=DNS:${HOST}" >/dev/null 2>&1
chmod 0644 "$TMP/tls/fullchain.pem"
chmod 0600 "$TMP/tls/privkey.pem"

"$VENV_PY" -B - "$TMP/secrets" <<'PY'
import json
import os
import secrets
import sys
from pathlib import Path
from cryptography.fernet import Fernet

out = Path(sys.argv[1])

def write_secret(name: str, content: str, mode: int = 0o600) -> None:
    p = out / name
    fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(content)
    p.chmod(mode)

prov_pw = secrets.token_hex(24)
owner_pw = secrets.token_hex(24)
app_pw = secrets.token_hex(24)
backup_pw = secrets.token_hex(24)

write_secret("provisioner_password", prov_pw + "\n")
write_secret("owner_password", owner_pw + "\n")
write_secret("app_password", app_pw + "\n")
write_secret("backup_password", backup_pw + "\n")
write_secret("runtime.pgpass", f"db:5432:sms:sms_app_user:{app_pw}\n")
write_secret("owner.pgpass", f"db:5432:sms:sms_owner:{owner_pw}\n")
write_secret("backup.pgpass", f"db:5432:sms:sms_backup:{backup_pw}\n")
write_secret("signing_key", secrets.token_hex(32) + "\n")
write_secret("mfa-keys.json", json.dumps({"active": "v1", "keys": {"v1": Fernet.generate_key().decode()}}) + "\n")
PY

cat > "$TMP/verify.env" <<EOF
SMS_PUBLIC_HOST=${HOST}
SMS_DATABASE=sms
DATABASE_URL=postgresql+psycopg2://sms_app_user@db/sms
SMS_PROXY_IP=172.30.99.6
SMS_EDGE_SUBNET=172.30.99.0/29
SMS_SECRETS_DIR=${TMP}/secrets
SMS_TLS_DIR=${TMP}/tls
SMS_BACKUP_DIR=${TMP}/backups
SMS_BACKUP_ENCRYPTED_STORAGE=1
EOF
chmod 0600 "$TMP/verify.env"

cat > "$TMP/override.yml" <<EOF
services:
  nginx:
    ports: !override
      - "127.0.0.1:${HTTP_PORT}:80"
      - "127.0.0.1:${HTTPS_PORT}:443"
EOF

echo "2/8 Validating and building unified Docker images..."
dc --profile operations config --quiet
dc build web frontend

echo "3/8 Starting PostgreSQL 18 and provisioning least-privilege roles..."
dc up -d --wait db
dc exec -T db psql -X --no-password -U sms_provisioner -d postgres \
  -v ON_ERROR_STOP=1 -v sms_database=sms -f /opt/sms/sql/init_db_roles.sql >/dev/null

# Set role passwords via psql variables piped over stdin (never in process argv).
{
  printf "ALTER ROLE sms_owner PASSWORD '%s';\n" "$(cat "$TMP/secrets/owner_password")"
  printf "ALTER ROLE sms_app_user PASSWORD '%s';\n" "$(cat "$TMP/secrets/app_password")"
} | dc exec -T db psql -X --no-password -U sms_provisioner -d sms -v ON_ERROR_STOP=1 >/dev/null

echo "4/8 Running database migrations and applying runtime + backup grants..."
dc --profile operations run --rm migrate
dc exec -T db psql -X --no-password -U sms_provisioner -d sms \
  -v ON_ERROR_STOP=1 -f /opt/sms/sql/apply_runtime_grants.sql >/dev/null
dc exec -T db psql -X --no-password -U sms_provisioner -d sms \
  -v ON_ERROR_STOP=1 -f /opt/sms/sql/provision_backup_role.sql >/dev/null
{
  printf "ALTER ROLE sms_backup PASSWORD '%s';\n" "$(cat "$TMP/secrets/backup_password")"
} | dc exec -T db psql -X --no-password -U sms_provisioner -d sms -v ON_ERROR_STOP=1 >/dev/null

echo "5/8 Seeding synthetic verification data into ephemeral DB..."
# Run seed-initial and demo_seed against the ephemeral DB using testing mode
# inside a one-off container (production image never includes demo_seed.py).
dc run --rm --no-deps \
  -e SMS_ENV=testing \
  -e TRUSTED_HOSTS=localhost,127.0.0.1 \
  -e DATABASE_URL=postgresql+psycopg2://sms_app_user@db/sms \
  -e PGPASSFILE=/run/secrets/runtime_pgpass \
  -e SMS_SECRET_KEY_FILE=/run/secrets/runtime_signing_key \
  -e SMS_MFA_KEY_FILE=/run/secrets/runtime_mfa_keyring \
  -v "$ROOT/frontend/scripts/demo_seed.py:/tmp/demo_seed.py:ro" \
  web python -B - <<'PY' > "$TMP/credentials.json"
import json
import secrets
import sys
from sqlalchemy.orm import Session

sys.path.insert(0, "/tmp")
sys.path.insert(0, "/workspace/frontend")
sys.path.insert(0, "/workspace/SMS_Thesis_V2")

from app.extensions import db
from app.production import load_signing_key
from app.services.seed_service import seed_initial
from frontend_app import create_frontend_app
import demo_seed

def make_app():
    return create_frontend_app({"SECRET_KEY": load_signing_key("/run/secrets/runtime_signing_key")})

app = make_app()
admin_pw = secrets.token_urlsafe(16) + "Aa1"
with app.app_context(), Session(db.engine) as session:
    seed_initial(session, lambda: admin_pw, admin_code="ADM-001")

creds = {"accounts": {"ADM-001": {"role": "super_admin", "user_code": "ADM-001", "password": admin_pw}}}
term_id = demo_seed.seed_records(app, creds)
demo_seed.publish_term(make_app, creds, term_id)
print(json.dumps(creds))
PY
chmod 0600 "$TMP/credentials.json"

echo "6/8 Starting web, frontend, and Nginx TLS edge and checking network/header posture..."
dc up -d --wait web frontend nginx

# Confirm web and db expose zero host ports.
for svc in web db; do
  cid="$(dc ps -q "$svc")"
  ports="$(docker inspect --format '{{range $p, $conf := .NetworkSettings.Ports}}{{if $conf}}{{$p}} {{end}}{{end}}' "$cid")"
  if [ -n "$ports" ]; then
    echo "FAIL: Service $svc published unexpected host ports: $ports" >&2
    exit 1
  fi
done
echo "  OK: web and db publish zero host ports."

# Confirm HTTP -> HTTPS 308 redirect for configured host.
http_status="$(curl -sS -o /dev/null -w '%{http_code}' -H "Host: ${HOST}" "http://127.0.0.1:${HTTP_PORT}/login")"
http_loc="$(curl -sS -D - -o /dev/null -H "Host: ${HOST}" "http://127.0.0.1:${HTTP_PORT}/login" | tr -d '\r' | awk 'tolower($1)=="location:"{print $2}')"
[ "$http_status" = "308" ] || { echo "FAIL: Expected HTTP 308 redirect, got $http_status" >&2; exit 1; }
[ "$http_loc" = "https://${HOST}/login" ] || { echo "FAIL: Unexpected redirect target: $http_loc" >&2; exit 1; }
echo "  OK: HTTP 308 redirects to https://${HOST}/login."

# Confirm unknown host is dropped (444 / empty reply).
if curl -sS -m 5 -H "Host: evil.example" "http://127.0.0.1:${HTTP_PORT}/login" >/dev/null 2>&1; then
  echo "FAIL: Unknown Host header should have been rejected" >&2
  exit 1
fi
echo "  OK: Unknown Host header rejected."

# Confirm HTTPS health endpoint and security headers.
hdrs="$(curl -skS -D - -o /dev/null --resolve "${HOST}:${HTTPS_PORT}:127.0.0.1" "https://${HOST}:${HTTPS_PORT}/health" | tr -d '\r')"
printf '%s\n' "$hdrs" | grep -qi "^HTTP/.* 200" || { echo "FAIL: HTTPS /health did not return 200" >&2; exit 1; }
printf '%s\n' "$hdrs" | grep -qi "^strict-transport-security: max-age=31536000" || { echo "FAIL: Missing HSTS header" >&2; exit 1; }
printf '%s\n' "$hdrs" | grep -qi "^x-frame-options: DENY" || { echo "FAIL: Missing X-Frame-Options" >&2; exit 1; }
printf '%s\n' "$hdrs" | grep -qi "^x-content-type-options: nosniff" || { echo "FAIL: Missing nosniff header" >&2; exit 1; }
echo "  OK: HTTPS /health returned 200 with HSTS, X-Frame-Options, and nosniff."

echo "7/8 Running all Playwright E2E flows over HTTPS through Nginx..."
BASE_URL="https://${HOST}"
if [ "$HTTPS_PORT" != "443" ]; then
  BASE_URL="https://${HOST}:${HTTPS_PORT}"
fi
(
  cd "$ROOT/frontend/web"
  E2E_BASE_URL="$BASE_URL" \
  E2E_CREDENTIALS_PATH="$TMP/credentials.json" \
  E2E_IGNORE_HTTPS_ERRORS=1 \
  npm run test:e2e
)

echo "8/8 Running PostgreSQL 18 backup and clean-database restore drill..."
dc --profile operations run --rm -T backup
archive="$(find "$TMP/backups" -maxdepth 1 -type f -name 'school_db_*.sql.gz' | head -n 1)"
[ -n "$archive" ] && [ -s "$archive" ] || { echo "FAIL: Backup archive not created" >&2; exit 1; }
gzip -t "$archive"
echo "  OK: Backup archive created and passed gzip -t ($(basename "$archive"))."

# Provision a separate clean database owned by sms_owner and restore into it as sms_owner.
dc exec -T db psql -X --no-password -U sms_provisioner -d postgres -v ON_ERROR_STOP=1 \
  -c "CREATE DATABASE sms_restore_drill OWNER sms_owner ENCODING 'UTF8' TEMPLATE template0;" >/dev/null
{
  printf 'SET SESSION AUTHORIZATION sms_owner;\n'
  gzip -dc "$archive"
} | dc exec -T db psql -X --no-password --single-transaction -v ON_ERROR_STOP=1 \
  -U sms_provisioner -d sms_restore_drill >/dev/null
dc exec -T db psql -X --no-password -U sms_provisioner -d sms_restore_drill \
  -v ON_ERROR_STOP=1 -f /opt/sms/sql/apply_runtime_grants.sql >/dev/null

live_summary="$(dc exec -T db psql -X -At --no-password -U sms_provisioner -d sms -c \
  "SELECT (SELECT version_num FROM alembic_version), (SELECT count(*) FROM users), (SELECT count(*) FROM student_profiles), (SELECT count(*) FROM term_results), (SELECT count(*) FROM audit_logs), (SELECT full_name_kh FROM student_profiles WHERE student_code = 'STU-P01');")"
restored_summary="$(dc exec -T db psql -X -At --no-password -U sms_provisioner -d sms_restore_drill -c \
  "SELECT (SELECT version_num FROM alembic_version), (SELECT count(*) FROM users), (SELECT count(*) FROM student_profiles), (SELECT count(*) FROM term_results), (SELECT count(*) FROM audit_logs), (SELECT full_name_kh FROM student_profiles WHERE student_code = 'STU-P01');")"

[ "$live_summary" = "$restored_summary" ] || {
  echo "FAIL: Restored DB mismatch!" >&2
  echo "  live:     $live_summary" >&2
  echo "  restored: $restored_summary" >&2
  exit 1
}
echo "  OK: Clean-database restore verified identical ($restored_summary)."
echo ""
echo "ALL DOCKER HTTPS AND BACKUP/RESTORE CHECKS PASSED."
