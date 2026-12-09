# Stage 2 — Database models and seed CLI

**Implemented for local synthetic use, 03 December 2026 (Asia/Phnom_Penh).** This is a persistence and bootstrap increment, not completion of G1–G4 or a usable school system. No production database, real child records, live deployment or Git commit was used.

## Authorized scope and reconciliation

The user explicitly selected **“Follow ARCHITECTURE.md models (recommended)”** after the simplified Stage 2 list was compared with the repository design. That choice authorizes the architecture-aligned schema below. It does not approve unresolved school policy or the next implementation prompt.

| Requested shorthand | Implemented architecture contract |
|---|---|
| User with school demographics | `User` login account; independent `StudentProfile`, `TeacherProfile`, `GuardianProfile` with nullable unique compatible account links |
| ParentStudent | `GuardianLink`, with verified authority, active-pair uniqueness and retained revoked records |
| GradeProgram | `GradeLevel`, versioned `Curriculum`, `CurriculumSubject`; separate `CourseProgram` sample catalog |
| Subject coefficient/max as Float | Stable `Subject`; Decimal `PolicySubject.coefficient`, `Assessment.max_score`/`weight`, `StudentScore.score` |
| Mutable global grading and attendance settings | Draft, versioned `GradingPolicy`; `SchoolSetting` only accepts bilingual school/report headings |
| Term.is_locked | Term lifecycle state with write restrictions and a selected frozen policy belonging to that term |
| Attendance present/absent default | Session plus dated enrollment record; default **unmarked** |
| Score draft/submitted/overridden | Gradebook submission state separate from recorded/missing/absent/exempt score state |
| audit target_table/old_data/new_data/IP/UA | Architecture names `target_type`, `before_data`, `after_data`, correlation ID and minimized `source_context`; CLI needs no IP/UA |
| Plain mfa_secret | Reserved ciphertext/key-version fields constrained to NULL, MFA disabled until the identity/encryption increment |

`Curriculum.curriculum_version`, `GradingPolicy.policy_version` and `CourseProgram.program_version` distinguish business versions from each row's optimistic `version`. Guardian verification uses a bounded reference identifier, not a copied identity document. `SchoolSetting.key` is its primary key, as specified by the architecture.

The 26 tables are exported from `app/models/__init__.py`. They cover all requested concepts and necessary prerequisites. Deferred tables are AuthSession, ActivationToken, Progression, CalendarEvent, publication/results/corrections and course operational tables. `Term.current_publication_id` will arrive with its actual publication FK; there is no dangling placeholder column. The requested short-course samples authorize only their catalog table, not FR-40 workflows.

## Files and schema effects

- `app/models/`: shared exact-number/UTC types; accounts/profiles/audit; academic references, enrollment, scheduling, operations, grading and course catalog models.
- `app/cli.py`, `app/services/seed_service.py`, `app/services/audit_service.py`: hidden credential prompt, transactional/idempotent demo bootstrap and allowlisted audit construction.
- `app/__init__.py`: registers metadata and the CLI without opening a database connection. `app/config.py`: hides bound SQL parameters in exception/log formatting.
- `migrations/versions/0001_stage_2_architecture_models.py`: reviewed initial Alembic baseline, materialized SQL types, explicit cyclic policy FK. `migrations/sql/0001_*.sql` are immutable revision assets for triggers, grants and safe downgrade checks.
- `migrations/env.py`: owner connection only for migration commands; runtime engine never uses it. Owner and runtime URLs must identify the same endpoint/database.
- `scripts/apply_runtime_grants.sql`: adds the explicitly requested course catalog to the allowlist. `alembic_version` and unknown tables remain inaccessible to runtime.
- Tests, this runbook, README, architecture, system-design/playbook/testing notes and requirement traceability record the actual increment.

Revision `0001` creates tables in an empty Stage 1 database; there is no legacy student-data transformation. Bigint generated identities, indexed foreign keys, RESTRICT deletion, partial unique keys, date-range exclusions, JSONB, NUMERIC and timezone-aware timestamps are used. No new dependencies were introduced; Stage 1's exact dependency pins are retained.

## Database integrity and locking

Stage 2 uses a conservative **single transaction advisory lock before every domain INSERT/UPDATE/DELETE statement**, followed by database checks at READ COMMITTED. Other isolation levels are rejected for these writes, avoiding stale-snapshot capacity checks. All writers must acquire this lock before selecting rows `FOR UPDATE`; bootstrap takes its own idempotency lock first, then this domain lock. Normal reads remain concurrent. This deliberately limits write throughput for the single-school foundation; replacing it with the architecture's finer term/student/resource lock order requires a later reviewed migration and concurrency tests. It is not a performance benchmark or a claim of cross-process safety from Python locks.

The migration enforces compatible profile/account roles, last-active-super-admin preservation, verified guardian links, year/term date bounds, unique current year, immutable curriculum identity, section/room capacity, dated enrollment eligibility and capacity over every intersecting interval. Assignment scope and recurrence dates are checked; timetable conflicts compare teacher/room/section and actual shared weekday occurrences. Zero-length and overnight intervals are rejected.

Scores require a matching open term, selected frozen policy, assignment offering and dated enrollment. Recorded zero is valid; nonrecorded values must be NULL, and maximum/range/finite checks apply. Freeze checks include required offerings and assessment weights totaling exactly 100. Frozen policy children cannot change. Attendance requires a valid local date/recurrence and the corresponding UTC scheduled end; submission requires explicit marks for the eligible roster. Submitted books and locked attendance resist ordinary edits. Mutable row versions reject stale ORM updates; database triggers advance versions for direct SQL updates too.

Python bind types reject float, NaN/infinity, excessive precision and naive event timestamps. Raw SQL with a NUMERIC typmod can round before a trigger sees the value; application/import writers must use the validated types and service contracts. PostgreSQL independently rejects nonfinite/out-of-range persisted scores. No calculation silently changes the existing Decimal/rounding kernel.

Runtime gets table SELECT/INSERT/UPDATE, **no DELETE/TRUNCATE**, and sequence USAGE/SELECT. Audit has SELECT/INSERT only and an additional mutation-rejecting trigger. Trigger functions have invoker rights and no public/runtime EXECUTE grants. The database owner remains a trusted operator able to change DDL; this is not protection against a malicious owner.

These constraints are structural protections, not complete business workflows or database row-level authorization. Publication, calendar cancellation, attendance edit windows, gradebook return/approval, revisions, transfer orchestration, term reopening and field/object policies still require their later services, audit and acceptance tests. In particular, submitted attendance is read-only until locking in this increment, and submitted books cannot return/review yet. Authentication and every academic HTTP endpoint remain closed by the existing default-deny guard; Flask-Login's loader still returns no identity.

## Local migration and bootstrap

Use the Python 3.12 virtual environment and provision roles/database using [Stage 1 instructions](STAGE_1_FOUNDATION.md). Configure `SECRET_KEY`, `SMS_ENV=development` and `DATABASE_URL` for **sms_app_user** in protected local configuration. The following URLs contain no passwords; a protected `.pgpass` can supply them. Use the same host/port/database and connection options for both identities.

```bash
source .venv/bin/activate
# In a separate operator shell/process only; never the deployed worker config:
export SMS_MIGRATION_DATABASE_URL='postgresql+psycopg2://sms_owner@127.0.0.1/sms'
flask --app 'app:create_app' db upgrade
unset SMS_MIGRATION_DATABASE_URL

# Runtime identity from DATABASE_URL; no password option or default password:
flask --app 'app:create_app' seed-initial
```

The CLI prompts privately twice for a new 15–256 character admin password. It creates `ADM-001` (normalized login `adm-001`) with scrypt hashing and `must_change_password=True`. `--admin-code` selects a different uppercase code before the first bootstrap. An existing active super admin with that code is preserved without another prompt. Bootstrap refuses a different second super admin. It is not an account-management command or a login screen.

One transaction creates **35 domain records and 35 audit rows** on an empty database:

- 1 initial super admin; no student, guardian or teacher records.
- 12 grade levels G1–G12, with primary/lower/upper secondary labels.
- 16 curriculum versions: general for grades 1–12 plus Science and Social Science examples for grades **11–12**, as requested. D-03 still governs actual stream start.
- A non-current `DEMO-2026` year and setup `DEMO-S1` term; these dates are demonstration fixtures, not a Cambodian school-calendar claim.
- An unselected **draft demo** policy: A 90, B 80, C 70, D 60, E 50, F 0; pass 50 and attendance warning 80. Other rule fields are explicitly provisional examples. No scale is described as official MoEYS policy.
- Three independent demo course catalogs: ENG-L1, CHN-L1 and COMP-1. No course module/intake/enrollment functionality.

A rerun verifies existing seed values and creates nothing when complete. It never resets a password, unfreezes rules, reactivates references or overwrites changed values. Conflicts, overlapping reference data, invalid credentials or audit-write failures roll back the entire attempted increment. Academic fixtures are always demo data and the command refuses production mode. Secret values, password hashes, MFA material and raw tokens are excluded from audit payloads and CLI output. The audit helper currently supports only the reviewed seed actions/fields; each later service must extend its allowlist deliberately.

Upgrade includes the frozen grant asset atomically. For later reviewed revisions, use the maintained post-migration script as the owner:

```bash
psql -X -h 127.0.0.1 -U sms_owner -d sms -v ON_ERROR_STOP=1 -f scripts/apply_runtime_grants.sql
```

Never run migrations while serving writes. `flask db downgrade base` works only when every domain table is empty. It refuses populated schemas, including seed/audit data; use a reviewed forward repair or approved restore for a populated system. Tests truncate only their own disposable databases with owner rights. No reset/truncate command is offered for an operator's existing database.

## Verification and review gate

Final execution on Python 3.12.12 / PostgreSQL 18.7 / macOS arm64:

| Check | Observed result |
|---|---|
| Full pytest suite with `SMS_TEST_PG_BIN` | **214 passed in 7.09s; zero skips** |
| Existing baseline before editing | 143 passed in 1.22s |
| `python -m pip check` | No broken requirements found |
| `python -m compileall -q app migrations tests` | Exit 0 |
| Ruff `--select F` over new/changed model, service, migration and test files | All checks passed |
| Ruff format check over those files and test fixtures | 21 files already formatted |

The 71 added tests provide partial evidence for FR-01, FR-05, FR-07–14, FR-17, FR-19, FR-23–25, the requested FR-40 catalog and FR-42, plus relevant persistence/security portions of NFR-01–07 and NFR-11–14. Requirement traceability stays **in_progress**; no full requirement acceptance or release gate is marked passed. The final changes comprise 26 added files, 14 modified files and removal of the empty migrations `.gitkeep`; no dependency pin changed.

 All database checks use a temporary PostgreSQL 18.7 socket-only cluster under `/tmp`, created and removed by pytest. External database URLs are ignored; Stage 1 probe tables and the actual Stage 2 schema use separate databases.

Run the full suite with installed PostgreSQL 18 binaries:

```bash
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q
.venv/bin/python -m pip check
.venv/bin/python -m compileall -q app migrations tests
```

Without `SMS_TEST_PG_BIN`, database tests explicitly skip; such a run is not database acceptance. Tests cover migration round trips/schema comparison/offline SQL, populated downgrade refusal, owner/runtime separation, exact types, role compatibility, optimistic writes, seed success/failure/repeat/concurrency, audit atomicity/redaction/privileges, academic bounds, locked history and concurrent last-seat/timetable/last-admin races. Existing default-deny/CSRF tests remain in the full suite. Database Unicode round trips include Khmer fixtures.

Manual code/DDL review checked the 26-table registry, FK indexes, grant allowlist, static migration independence, hidden CLI prompt and absence of added academic routes or credentials. No new UI was introduced; Khmer shaping/mobile/PDF rendering, real authenticated object-access tests, publication history, full workflow audits, performance, Linux/native WeasyPrint packaging and school UAT are **not verified by this stage**. D-03–05, D-07–12, D-14 and D-15 remain unresolved policy/release decisions. Human review of this increment is the next gate; no later prompt has been started.

Implementation references checked on 03 December 2026: [Werkzeug password helpers](https://werkzeug.palletsprojects.com/en/stable/utils/#werkzeug.security.generate_password_hash), [SQLAlchemy version counters](https://docs.sqlalchemy.org/en/21/orm/versioning.html), [PostgreSQL constraints](https://www.postgresql.org/docs/18/ddl-constraints.html), and [Alembic autogeneration and manual review](https://alembic.sqlalchemy.org/en/latest/autogenerate.html). These technical sources do not establish school policy.
