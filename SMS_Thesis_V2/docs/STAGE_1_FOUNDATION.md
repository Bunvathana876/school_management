# Stage 1 — Foundation and database roles

**Date:** 03 December 2026 (Asia/Phnom_Penh). **Status:** implemented foundation, submitted for review; no school-policy approval or full G1 acceptance implied.

## Scope and decisions

The user's Stage 1 request authorizes directories, configuration, extensions, the factory/error templates, dependency pins, entry point and database-role SQL. It does not authorize login, MFA, profiles, grading, a populated database, deployment or the next build stage. Existing pure domain functions are unchanged. All architecture directories exist; Python packages have `__init__.py`, and empty resource directories have `.gitkeep`. Future feature modules, Docker/Nginx configuration, fonts, backup utilities and migration revisions are not represented by misleading executable placeholders.

| Decision | Applied interpretation | Evidence / remaining boundary |
|---|---|---|
| D-11 driver | `psycopg2-binary`, using `postgresql+psycopg2` | Explicit Stage 1 request supersedes the proposed psycopg 3 choice. Exact installed packages are pinned in requirements.txt |
| D-11 test platform | Python 3.12.12, PostgreSQL 18.7, macOS arm64 | Real isolated PostgreSQL role tests passed; target Linux/container/native-library parity remains a later deployment check |
| D-11/D-12 runtime DELETE conflict | Requested CRUD grants followed by history/audit revocations in the same transaction | Preserves the user's instruction to strictly follow ARCHITECTURE.md. No effective DELETE on current core tables; unknown/new tables receive no runtime grants |
| D-08/D-12 identity and permissions | Public health/assets only; every other declared route denied | No role permissions broadened. Full server sessions, RBAC/ABAC, MFA and audit service remain later stages |
| D-01–D-15 school/release policy | Existing unresolved decisions retained | This technical increment is not blanket baseline approval |

## Local setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
cp .env.example .env
python -c 'import secrets; print(secrets.token_hex(32))'
```

Put the generated value in the private `.env` file as `SECRET_KEY`, and supply a PostgreSQL `DATABASE_URL` for `sms_app_user`. The generated value is for local use and must never enter source control, screenshots, audit or test evidence. Use protected credentials or `.pgpass` with restrictive file permissions; percent-encode reserved characters if a password is included in a URL. `.env.example` contains no working credential.

Run `python run.py`, then open `http://127.0.0.1:5000/health`. Root and future feature URLs return 404; there is no fake login page or dashboard. `run.py` loads only the project-local `.env` without replacing an injected environment, binds loopback, and refuses a non-development configuration. Importing `run.py` does not start a server.

`create_app()` accepts `development`, `testing`, `production`, one of the named config classes, or a configuration mapping. Environment is read at factory invocation, not module import. Missing/short secrets, invalid URLs, owner credentials, non-PostgreSQL drivers, additional database binds and disabled global CSRF fail startup. Tests use an ephemeral secret when absent and a PostgreSQL URL without establishing a connection. No SQLite fallback exists.

Production requires an injected `SECRET_KEY`, runtime `DATABASE_URL`, explicit comma-separated `TRUSTED_HOSTS`, `SMS_ENV=production`, Secure/HttpOnly/Strict cookies, HTTPS and debug/testing off. `FLASK_DEBUG=1` is also rejected. The app does not trust client `X-Forwarded-*` headers; trusted reverse-proxy adaptation remains an explicit later deployment task. Do not point Gunicorn directly at public HTTP. A production configuration class is not proof that the production topology has been deployed or tested.

## Provisioning roles

Run these commands only on the intended authorized development/demo PostgreSQL cluster. This task exercised them exclusively in a disposable test cluster. `psql` reads credentials through the operator's protected connection; the scripts never embed, print or change passwords.

```bash
# Connect to the maintenance DB as the cluster provisioning administrator.
psql -X -v ON_ERROR_STOP=1 -d postgres -v sms_database=sms -f scripts/init_db_roles.sql
```

The script accepts `sms` or a name such as `sms_development`, creates `sms_owner` and `sms_app_user` if absent, and creates a UTF-8 database owned by `sms_owner`. Both roles have LOGIN but no initial password, superuser, CREATEDB, CREATEROLE, replication, BYPASSRLS or inheritance. Set credentials interactively through a protected administrator psql session:

```text
\password sms_owner
\password sms_app_user
```

Do not use passwords as `psql -v` values or place them in shell/SQL command text. Production host authentication must use the approved authenticated connection policy; the test fixture's private-socket trust configuration is never a deployment template.

Existing elevated roles, memberships, runtime-owned objects or a database with an unexpected owner cause a nonzero failure for operator review. Existing passwords are not reset and unrelated databases are not taken over. Provisioning requires an administrator; runtime cannot create databases, roles, schemas, tables or temporary tables, inherit/set the owner role, change sequences with `setval`, or truncate records.

The runtime role receives CONNECT to the chosen database and USAGE on its `public` schema. Database PUBLIC CONNECT/TEMP/CREATE and schema PUBLIC CREATE are revoked. New owner-created tables/sequences/functions have no automatic runtime/PUBLIC grants. Run migrations as the separate owner identity; never inject its URL into the Flask runtime. Stage 1 does not create an Alembic environment/revision or any application table. The Flask-Migrate CLI is registered; schema initialization and separate owner-engine migration configuration belong to the reviewed schema increment.

## Post-migration privilege command

Before runtime traffic resumes after a reviewed migration, connect as `sms_owner` (or the authorized provisioning administrator) to the intended SMS database:

```bash
psql -X -v ON_ERROR_STOP=1 -U sms_owner -d sms -f scripts/apply_runtime_grants.sql
```

The helper is also invoked by the bootstrap script for existing tables. It validates the database owner/runtime role, takes a transaction advisory lock, clears existing public/runtime grants, then grants only explicitly listed core tables. The requested SELECT/INSERT/UPDATE/DELETE baseline is immediately narrowed in the same transaction. Every core table loses DELETE/TRUNCATE; `audit_logs`, `term_results` and `term_result_subjects` additionally lose UPDATE. Associated owned serial/identity sequences receive USAGE and SELECT, never UPDATE. New/unknown tables and sequences stay inaccessible until reviewed into the allowlist. Views cannot masquerade as approved tables.

The explicit audit restriction is:

```sql
REVOKE UPDATE, DELETE, TRUNCATE ON TABLE public.audit_logs FROM sms_app_user;
```

It is guarded in the script because an empty Stage 1 database has no audit table. No concurrent connection sees the intermediate CRUD grant. A failed review rolls back the grant transaction, and the operator must leave runtime traffic stopped until a successful repair. Row-state protection for frozen policies and published batches, domain/audit transaction behavior, audit redaction and authorized audit viewing require later models/services/triggers. Database ownership remains trusted; append-only runtime grants do not make the owner's audit tamper-proof.

PostgreSQL default privileges apply to objects created by the specified role, which is why both migration identity and post-migration grants are explicit. See [PostgreSQL ALTER DEFAULT PRIVILEGES](https://www.postgresql.org/docs/18/sql-alterdefaultprivileges.html). The requested binary psycopg driver is used for this stage; review the packaging/native-library strategy before live deployment, as its maintainers recommend a source build for production. [Psycopg installation](https://www.psycopg.org/docs/install.html)

## Verification evidence

Dependencies were installed in the project `.venv`, imported successfully and checked with pip; all 39 resolved direct/transitive packages are exactly pinned. Tested application components include Flask 3.1.3, Flask-SQLAlchemy 3.1.1, SQLAlchemy 2.1.9, Flask-Migrate 4.1.0, Flask-Login 0.6.3, Flask-WTF 1.3.0 and psycopg2-binary 2.9.13. PyOTP/QR/Pillow/WeasyPrint imports are dependency smoke checks only, not acceptance of future MFA/PDF features.

The host's PostgreSQL was 17.5 and Docker was stopped. PostgreSQL 18.7 was built into a temporary directory from the official release source, verified against SHA-256 `441dfae4280cae3e0425e5f876f80559fb0731c140f1aae22b3e5a54d0411bfd`. The test-only build omitted ICU/readline/zlib; it is not the final production image. Tests initialize a fresh cluster under a mode-0700 `/tmp` directory with no TCP listener and a mode-0700 Unix socket, and stop/remove it afterward. No installed database service was started or existing cluster modified.

### Reproduce automated checks

```bash
# Point to a complete PostgreSQL 18+ installation, including initdb/pg_ctl/psql.
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q
.venv/bin/python -m pip check
SMS_ENV=testing .venv/bin/python -m flask --app app:create_app routes
SMS_ENV=testing .venv/bin/python -m flask --app app:create_app db --help
```

The actual regression invocation in this session resolved the temporary build directory with:

```bash
SMS_TEST_PG_BIN="$(python3 -c 'import json; print(json.load(open("/tmp/sms_stage1_pg18.json"))["bin"])')" .venv/bin/python -m pytest -q
```

That temporary locator is local execution evidence, not a portable setup requirement. Without `SMS_TEST_PG_BIN`, the 29 PostgreSQL tests explicitly skip; do not report that run as database acceptance.

| Check | Observed result |
|---|---|
| Final pytest regression with PostgreSQL 18.7 | **143 passed, 0 skipped, 0 failed in 1.74s**: 67 domain tests, 2 starter factory tests, 45 foundation tests and 29 real PostgreSQL tests |
| `python -m pip check` | No broken requirements found |
| Imports of all 13 requested direct packages | Passed, including native WeasyPrint import |
| Flask route inspection | Only `health` and packaged `static` endpoints |
| Flask-Migrate CLI help | Passed; no migration applied or domain schema claimed |
| Real SQL privileges | CONNECT, SELECT, INSERT, UPDATE and sequence access pass; audit UPDATE/DELETE/TRUNCATE, history DELETE, schema/role creation and SET ROLE fail |
| SQL repeated/concurrent execution | Reapplication preserves fixture history; two grant processes complete with audit restrictions retained; failed table review rolls grants back |
| HTTP security/config | Missing/invalid config denied; all unsafe methods require valid CSRF; forged role/MFA session claims denied; untrusted Host/HTTP/forwarded-proto rejected; safe error responses |
| Browser smoke, Gunicorn loopback | English 404 error page visually reviewed at 360×900 and 1440×900; document width equals viewport, no horizontal overflow; screenshots retained |

Earlier failed runs are retained here as defect evidence: the first HTTP run was **112 passed, 1 failed** (untrusted-host error rendering); the first full run was **140 passed, 2 failed** (that issue and invalid psql database-name exit status). The base template now avoids host-dependent URL generation during a routing error; SQL validation raises an exception under ON_ERROR_STOP instead of unsupported `\quit 1`. Their regression tests pass. A final review also added a test rejecting the Flask CLI debug flag in production.

Browser automation used the connected Playwright fallback after the in-app browser execution tool was unavailable. Expected missing-page/favicon 404 console entries are not JavaScript crashes. The screenshots are [mobile](evidence/stage1/error-404-360.png) and [desktop](evidence/stage1/error-404-1440.png). These checks cover the simple English foundation error template, not full accessibility, Khmer shaping or bilingual report rendering.

## Traceability, files and remaining gates

| Requirements | Stage 1 contribution | Still incomplete |
|---|---|---|
| FR-04; NFR-01–04 | Default deny, no identity restoration, CSRF, cookie/transport/host/config safety and private-data exclusion | Real accounts, revocable sessions, MFA, route RBAC and object ABAC |
| FR-05; NFR-05–06 | Runtime audit/history grants and actual PostgreSQL negative/concurrent grant checks | Domain audit service, redaction, atomic mutation/audit and domain write races |
| FR-41; NFR-11–13 | Package/config/extension foundation, pinned install, explicit owner/runtime separation | Alembic schema, Linux container/TLS/private network, backup/restore and deployment |
| FR-42; NFR-14 | Executed foundation tests and evidence | Full P0 acceptance, UAT, code review by a human and complete security regression |

Files added/changed: `.gitignore`, `.env.example`, `requirements.txt`, `run.py`, `pytest.ini`; `app/__init__.py`, `config.py`, `extensions.py`, security guard/decorator/package, model/Blueprint/form package scaffolds, base/error templates and CSS; architecture resource-directory `.gitkeep` files; both SQL scripts; test package/fixtures and foundation/PostgreSQL tests; README, architecture/design/playbook/decision/testing/traceability documentation and this report with two screenshots. Existing `app/services/rules.py`, starter rule tests and historical starter evidence remain intact.

Migration effects are limited to operator-executed database/role/schema privilege provisioning; the scripts create no application tables. Synthetic probe tables exist only inside the disposable test fixture and are not domain models or migrations. There is no destructive rollback script: do not drop a real database/role to undo provisioning; an operator must review any later reversal against existing ownership/data.

No real child data, stored working credentials, live deployment or commit was introduced. No full five-gate authentication claim is made; protected resources remain denied. School policies and D-08/D-12/D-15 details remain unresolved for later stages. Native Khmer font packaging/translation, full PDF validation, production build/dependency security review, backups and external human review are outstanding. The temporary browser-test Gunicorn process was stopped after review; test PostgreSQL clusters stop and remove themselves. Stop at the Stage 1 review gate; do not start identity/schema features automatically.
