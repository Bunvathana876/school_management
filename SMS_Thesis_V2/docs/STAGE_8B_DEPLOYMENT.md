# Stage 8B: Deployment and backups

This is the technical deployment pipeline for FR-41, NFR-10 and NFR-13. It does not authorize a live launch, school data, a schema migration, or a new grading/security policy. D-11 target deployment and D-12 recovery objectives still require operator review.

## Local setup, migrate, and test

1. Use Python 3.12 and an approved PostgreSQL 18 **development** instance. From the project root run `python3.12 -m venv .venv`, `. .venv/bin/activate`, and `python -m pip install -r requirements.txt`. Install the WeasyPrint native dependencies for the local OS if running PDF checks.
2. Copy `.env.example` to a private `.env` (mode 0600); generate a development signing key with `python -c 'import secrets; print(secrets.token_hex(32))'`. Set the local runtime URL for `sms_app_user`, use a protected local pgpass for credentials, and make a separate local MFA key ring as described in [Stage 3B](STAGE_3B_AUTHENTICATION.md). Do not reuse production keys.
3. Against the disposable development instance only, provision `sms_owner` and `sms_app_user` with `scripts/init_db_roles.sql` as described in [Stage 1](STAGE_1_FOUNDATION.md). Run `flask --app 'app:create_app' db upgrade` with `SMS_MIGRATION_DATABASE_URL` naming `sms_owner` on the same endpoint as the runtime URL and with separately supplied owner authentication. Unset the owner URL after migration. Apply `scripts/apply_runtime_grants.sql` as the owner before starting traffic.
4. For a local synthetic demo only, run the existing `flask --app 'app:create_app' seed-initial` with the runtime configuration. Run `python run.py` and browse to `http://127.0.0.1:5000/login`. The seed command is intentionally disabled in production.
5. Run tests with a private PostgreSQL cluster made by pytest: `SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q`. For this stage alone, append `tests/test_production_deployment.py`.

## Prepare a deployment host

Use a reviewed Linux Docker Engine/Compose host, one approved public DNS name, and a valid certificate and private key for that name. This configuration assumes Nginx is directly internet-facing, not behind a CDN or another proxy; that topology would require a new trust review. Docker administration is privileged. Keep Docker's socket private and restrict SSH and firewall rules. Permit inbound TCP 80/443 to Nginx only; do not publish app or database ports.

1. Review the Dockerfile and the official base tags. In a real release, record and pin the pulled image digests and the built image digest in the release record; tags alone are mutable. Build and inspect the image on the actual deployment architecture before promoting it. The Dockerfile uses a four-worker non-root Gunicorn process and bundled WeasyPrint dependencies.
2. Copy `.env.production.example` to `/etc/sms/production.env` mode 0600. Set `SMS_PUBLIC_HOST` to a lowercase DNS name such as `school.example`, set the database name in both `SMS_DATABASE` and the `DATABASE_URL` path, and keep the URL password-free. Never add passwords to Compose environment variables. If the edge subnet conflicts, change both the configured `SMS_EDGE_SUBNET` and `SMS_PROXY_IP` together to a dedicated subnet and Nginx address.
3. Put `fullchain.pem` and `privkey.pem` in `SMS_TLS_DIR`, readable by the Nginx master in Docker (the key should not be group/world-readable). Put the files below in `SMS_SECRETS_DIR` outside the project; create even the profile-only files before invoking their jobs. Mounts use the source file's permissions/UID on Linux, so verify the numeric ownership on the target host. Do not run a front-end request until TLS and header behavior are verified.

| Secret file | Container consumer | Content and protection |
|---|---|---|
| `provisioner_password` | Database bootstrap only | Strong randomly generated provisioner password, private root-managed file |
| `runtime.pgpass` | Gunicorn only | `db:5432:sms:sms_app_user:<password>`, owner UID 10001, mode 0600 or 0400 |
| `owner.pgpass` | One-shot migration only | `db:5432:sms:sms_owner:<password>`, owner UID 10001, mode 0600 or 0400 |
| `backup.pgpass` | Backup only | `db:5432:sms:sms_backup:<password>`, owner UID 10001, mode 0600 or 0400 |
| `signing_key` | Gunicorn only | Independent generated signing key (64 hex characters recommended), owner UID 10001, mode 0600 or 0400 |
| `mfa-keys.json` | Gunicorn only | Valid versioned Fernet ring from [Stage 3B](STAGE_3B_AUTHENTICATION.md), owner UID 10001, mode 0600 or 0400 |

Use the configured database name instead of the example `sms` when creating pgpass entries. Escape backslashes and colons per [libpq password-file rules](https://www.postgresql.org/docs/18/libpq-pgpass.html). Never print secrets, put them in commands or check them into Git. Keep recoverable MFA key versions protected and separate from the database backup. [Compose secret mounts](https://docs.docker.com/compose/how-tos/use-secrets/) do not encrypt host files.

## Initialize, migrate, and start

Run from the project directory in an approved deployment window. These are operator instructions, not actions taken by Stage 8B.

```sh
dc() { docker compose --env-file /etc/sms/production.env "$@"; }
dc --profile operations config --quiet
dc build --pull web
dc up -d --wait db
# Example database name: sms. Substitute your configured name throughout.
dc exec -T db psql -X --no-password -U sms_provisioner -d postgres \
    -v ON_ERROR_STOP=1 -v sms_database=sms -f /opt/sms/sql/init_db_roles.sql
dc exec db psql -X --no-password -U sms_provisioner -d sms
# At the psql prompt, use \password sms_owner and \password sms_app_user,
# using the same values that you stored privately in the corresponding passfiles.
# Exit with \q.
dc --profile operations run --rm migrate
dc exec -T db psql -X --no-password -U sms_provisioner -d sms \
    -v ON_ERROR_STOP=1 -f /opt/sms/sql/apply_runtime_grants.sql
dc exec -T db psql -X --no-password -U sms_provisioner -d sms \
    -v ON_ERROR_STOP=1 -f /opt/sms/sql/provision_backup_role.sql
dc exec db psql -X --no-password -U sms_provisioner -d sms
# At the psql prompt, use \password sms_backup, then \q.
dc up -d --wait web nginx
```

The provisioning administrator uses the internal PostgreSQL Unix socket via an authorized Docker operator. The one-shot migration does not receive the runtime password or serve HTTP, and the runtime never receives owner/backup authentication. Back up and rehearse upgrades with the same volume layout before upgrading, never use `down -v` for routine operations, and apply reviewed grants again after migrations before reopening traffic. PostgreSQL 18 uses a named volume mounted at `/var/lib/postgresql` ([official image notes](https://hub.docker.com/_/postgres)).

An empty production database does not contain a usable admin account. Do not run the synthetic seed against it. An approved initial production admin provisioning procedure and acceptance with school test accounts are separate from this stage. Before onboarding users, verify expected HTTPS health, certificate and host rejection, HTTP 308 to HTTPS, headers and actual lack of database port publishing. The 10 MiB Nginx ceiling does not raise the application's tighter per-form limits. Nginx sets the edge CSP; Flask's narrower per-route CSP remains in force. The app trusts forwarded scheme/client IP only from the single configured peer. Confirm that remote clients cannot reach Gunicorn or PostgreSQL directly. Treat the web socket health check as liveness, not database readiness.

## Backup, schedule, and recover

1. Create `SMS_BACKUP_DIR` on a verified encrypted volume with mode 0700 and owner UID 10001. Provide protected off-host encrypted replication and independent key custody. Set `SMS_BACKUP_ENCRYPTED_STORAGE=1` only after these controls are checked; it is an operator attestation, not encryption performed by the script. Add monitoring for failed/missed runs, storage space, and off-host replication. A daily dump is a baseline; consider WAL archiving/PITR if approved recovery targets require it.
2. Run `dc --profile operations run --rm -T backup`. Check successful exit and the `school_db_YYYY-MM-DD_HHMM.sql.gz` UTC file. After a successful verified dump, only this job's files at least 30 days old are pruned. A failed dump preserves prior backups. If the job reports a stale lock, verify that no backup process is running and inspect the temporary lock directory before clearing it. The daily operator crontab example is in `scripts/backup_db.sh` (cron uses host-local time).
3. Drill against a **different, clean, isolated PostgreSQL instance**, not the production stack or database. Provision compatible roles and an empty database owned by `sms_owner`, using the scripts and the same PostgreSQL major version. Configure your separate restore authentication. From a Bash shell, after independently verifying the target and archive, run:

```bash
set -o pipefail
# Example: define ARCHIVE as the verified encrypted-storage path, and RESTORE_HOST
# as the isolated PostgreSQL endpoint. These must never be production targets.
gzip -t "$ARCHIVE" && gzip -dc "$ARCHIVE" | \
  psql -X --no-password --single-transaction -v ON_ERROR_STOP=1 \
    -h "$RESTORE_HOST" -U sms_owner -d sms_restore_drill -f -
```

A dump contains school records and not server roles or MFA keys; use only trusted backup files. Reapply and validate owner/runtime/backup grants explicitly. Check the Alembic revision, key row counts, foreign keys, publication and audit integrity, a controlled synthetic MFA operation with the recovered key ring, and a bilingual PDF. Before any approved recovery cutover, use a new signing key and a reviewed operator recovery procedure to revoke restored sessions and unused activation/reset artifacts, and validate credential state. Do not cut over from a drill. Measure time/data loss against the proposed 4h RTO/24h RPO and record any gaps. [PostgreSQL pg_dump scope and limitations](https://www.postgresql.org/docs/18/app-pgdump.html).

## Verification performed

- macOS, Python project environment and disposable PostgreSQL 18.7: **699 full-suite and 4 targeted tests passed, zero skips**. Backup evidence includes a successful restore to a clean database, round-tripped synthetic Khmer text, matching Alembic revision, read-only backup grants, retention, and an intentional failed dump that preserved previous files.
- Docker Compose 5.5.1 resolved both profiles; verification checked published ports, isolated database networking, the trusted proxy IP and service-specific secrets. Ruff and shell syntax checks passed. A real four-worker Gunicorn process on a temporary Mac loopback port loaded `run:app`, denied plain HTTP health requests and accepted the simulated trusted-edge HTTPS request. No live database was used.
- The Docker daemon was unavailable. The image build, in-container execution and Nginx/TLS handshake, production certificate and UID/mount behavior, real backup encryption/replication, deployment readiness and recovery objectives were not verified. No services were deployed.
