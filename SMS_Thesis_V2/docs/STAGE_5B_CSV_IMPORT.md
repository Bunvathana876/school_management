# Stage 5B — CSV onboarding

03 December 2026 · Implemented technical increment; school acceptance remains pending.

## Scope and decisions

The user selected **“Keep architecture: profiles and non-secret summary (Recommended)”** and **“Require every row valid (Recommended)”**. This resolves the request's credential-download and partial-import conflicts with ARCHITECTURE §9.3, FR-36 and AGENTS.md. Academic administrators import independent school profiles; super administrators retain account provisioning/activation. No passwords, activation tokens or MFA material enter CSV, job payloads or audit. Every row must pass before commit. Guardian CSV is the requested extension to FR-36 and FR-11; it creates pending relationships and grants no authority.

Affected requirements: FR-36 (AT-36), supporting FR-03–05, FR-10–12; NFR-03–07, NFR-11/12/14. The user authorizes this P1 increment, not other optional modules, school policy, complete G1/G2 or live use. Short-course enrollment remains deferred. No dependencies changed.

## User workflow

Academic administrator → **CSV import** at `/admin/academic/import` → download the matching header template → upload **CSV UTF-8 (comma delimited)** → review every row → explicitly confirm → download results.

| Type | Exact columns | Outcome |
|---|---|---|
| `students` | `full_name_kh,full_name_en,gender,date_of_birth,phone,email,class_section_code` | New StudentProfile plus dated K–12 Enrollment |
| `teachers` | `full_name_kh,full_name_en,gender,phone,email` | New TeacherProfile |
| `parent_links` | `parent_name_kh,parent_name_en,parent_phone,parent_email,student_user_code,relationship_kh,relationship_en` | New GuardianProfile plus pending GuardianLink |

Templates include a UTF-8 BOM. Imports use strict `utf-8-sig` decoding with or without BOM; Khmer names are not transliterated. Headers must match exactly, without extra/duplicate columns; column order can vary. File limit is **512 KiB**, row limit **200**, within the existing 1 MiB request limit. No raw upload or filename is retained. Invalid row values/errors remain in the response only. HTML escapes input and uses local licensed Khmer fonts.

Both Khmer and English names are required. Student birth dates use valid `YYYY-MM-DD`, not future dates; class codes are mandatory. Phone and email are optional contacts. Names/contacts/relationship labels have schema-aligned length limits; control/bidi characters and spreadsheet formulas are rejected. Phones accept digits, spaces, parentheses, hyphens and an optional leading `+`; emails use a conservative ASCII-address validator and normalized case. Gender is optional bounded text, not a new school policy enumeration.

Student uploads select **one editable K–12 term and one inclusive date interval** for the file. Class codes resolve within that term, since they are not globally unique. Classes require an active default room, curriculum and grade. Occupancy counts all intersecting historical enrollment segments, including completed/transferred history, against the smaller class/room capacity. Combined rows are checked together; none reserves a seat. Existing profiles, scores and attendance are never overwritten.

Duplicate contact email within the CSV or existing school profiles is rejected for review, including archived profiles. Matching Khmer/English names (plus birth date for students) also require manual review. These checks are conservative duplicate warnings, not identity verification; legitimate people sharing contacts/names use the reviewed individual workflow. Existing contacts are never used to merge identities or as login identifiers. Generated profile codes use `STU-<Phnom Penh year>-NNN`, `TCH-NNN`, `PAR-NNN` at commit, with a minimum three-digit suffix; archived codes are not reused. Accounts and profile codes occupy separate namespaces.

`student_user_code` resolves an eligible student account to its independent active student profile. It is not a student profile code or an interchangeable foreign key. Each guardian CSV row creates one new guardian profile and pending relationship. For multiple children of an existing guardian, use **Guardian access**. Imported pending links have no verification reference. The review form requires school verification attestation/reference, then redirects to the existing exact-link/version/action step-up confirmation. Direct verification without evidence is denied. Reference preparation grants no access. Native-reader validation and actual school verification procedures remain pending.

## Preview, commit and export boundaries

A valid upload creates one immutable `ImportJob`, bound to creator ID and account auth version. It stores raw-file SHA-256, normalized-payload SHA-256, normalized rows, term/date context and reference versions, row count, creation/expiry and state. This is an authorized server-side job; there is no client-carried PII payload/token. A job ID alone cannot authorize access. The creator can have at most **three live previews**, each valid for **15 minutes**. Invalid previews create no job or school record.

Every route requires a live full academic-admin session; object routes also require creator/auth-version scope before entering the service. Super admins and other roles are denied. POSTs require CSRF and explicit confirmation. The service reauthorizes inside the existing `sms:domain-write` PostgreSQL transaction lock, revalidates all row/duplicate/reference/capacity rules and then inserts every profile/related record and audit in the **same transaction**. A stale reference, filled seat, duplicate or required-audit failure rolls everything back. Repeated and concurrent commit of the same job returns its existing result without reapplying records or success audits. There is no skip-invalid mode.

`BULK_IMPORT_EXECUTED` records only kind, count and status. Per-record CREATE audits contain the existing reviewed code/ID/state allowlists. Names, contacts, CSV content, verification references, digests and secrets do not enter audit payloads. The super-admin audit viewer retains its academic redaction boundary. A download is audited before its bytes are released; audit failure prevents the download.

Results contain only `row,profile_code,profile_id,related_id,status`. They use proper CSV quoting, UTF-8 BOM and formula-safe cells. Responses are no-store, creator-scoped and attached under a fixed server-generated filename. The UI shows codes/status, not credential receipts.

| Routes under `/admin/academic` | Behavior |
|---|---|
| GET/POST `/import` | Upload, validate, show all errors or redirect to an owned preview |
| GET `/import/template?kind=...` | Exact header-only template |
| GET/POST `/import/<job_id>` | Owned preview/result; explicit whole-file commit |
| GET `/import/<job_id>/summary.csv` | Owned committed non-secret summary, audited release |
| GET/POST `/parent-links/<link_id>/review` | Prepare verification reference for an imported pending link; then existing step-up confirmation |

## Migration and operation

Revision **0006** is additive after 0005. It adds nullable `StudentProfile.phone/email`, nullable `TeacherProfile.gender`, and `import_jobs`. Existing profile values, versions, enrollment history, login accounts and prior migrations remain unchanged. Model exports include ImportJob. PostgreSQL checks enforce type/count/payload/expiry/lifecycle bounds, immutable preview identity/content, terminal result history and compatible academic creator/auth version. Runtime has SELECT/INSERT/UPDATE with guarded transitions, no DELETE/TRUNCATE, and no trigger-function execution grant. Audit remains append-only. Both migration grants and `scripts/apply_runtime_grants.sql` include the new table.

Use the existing separate migration-owner environment, with workers drained and no open application read transactions during schema changes:

```bash
# SMS_MIGRATION_DATABASE_URL is injected into this migration process only;
# DATABASE_URL continues to identify sms_app_user. Never store owner credentials in the web environment.
.venv/bin/flask --app run db upgrade
# As the authorized provisioning/migration operator, against the intended SMS DB:
psql -X -v ON_ERROR_STOP=1 -f scripts/apply_runtime_grants.sql
# Runtime identity; schedule at least every five minutes before operational use:
.venv/bin/flask --app run purge-import-previews
```

Preview expiry denies commit immediately. Physical personal-payload erasure occurs on a later preview/read request or the cleanup command; **no background scheduler is installed automatically**. Commit erases its payload in the domain/audit transaction. Cleanup changes technical job state only, never profiles or authority; non-secret job/result history remains. School retention approval remains open. Downgrade refuses any import history or populated added contact/gender fields instead of discarding them; use reviewed forward repair.

## Executed verification

Final full-suite result: **473 passed, zero skipped, in 59.48 seconds**. Python 3.12.12 / PostgreSQL 18.7, disposable socket-only test cluster, restricted runtime identity; no external database used. Commands:

```bash
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q --tb=short -o faulthandler_timeout=60
.venv/bin/python -m compileall -q app migrations tests
.venv/bin/python -m pip check
ruff check app/models/imports.py app/models/profiles.py app/models/__init__.py app/services/import_service.py app/services/academic_service.py app/services/audit_service.py app/blueprints/admin_academic.py app/forms/imports.py app/cli.py migrations/versions/0006_csv_onboarding.py tests/test_csv_import.py
```

The focused initial run passed 69 import/migration tests. Subsequent review added HTTP control-character checks, invisible formula cases, 200-row successful commit, real null-timestamp constraint checks and more race/history tests. A new test held a fixture read transaction while requesting DDL locks; the test now releases that transaction before migration, and checks PostgreSQL's actual SQLSTATE/message rather than exception SQL text. Complete migration parity, empty downgrade/upgrade, existing-data preservation, populated downgrade refusal and runtime privilege tests run against PostgreSQL. The final suite includes existing authentication, MFA, permissions, grading/history and Stage 5A regressions.

Coverage includes BOM/no-BOM Khmer round trips, quoted commas, invalid encoding/headers/quotes/rows/cells, file/request/row bounds, both names and dates, duplicate contacts and conservative name checks, whole-file capacity, stale references, identity changes, owner/role/anonymous denial, CSRF and explicit confirmation, request-body tampering, expiry/cleanup, code reuse prevention, audit rollback/redaction, audited summary failure, guardian verification and original enrollment preservation. Concurrent tests cover last seat, duplicate contact and repeated job commit. No branch-coverage percentage is claimed.

Scoped Ruff checks, compileall and pip dependency checks passed. A broader default Ruff scan reports pre-existing findings outside this increment (71 at scan time); they were not changed as part of CSV onboarding.

Synthetic browser inspection used connected Playwright because the Browser skill's required execution tool was unavailable. Verified login/MFA → invalid CSV with one valid/one error row → corrected preview → explicit commit → real file download. Inspected screenshots at **1440px desktop** and **390px mobile**, including Khmer glyphs, controls, row error text and completion. Mobile document width stayed 390px; wide CSV tables scroll inside their container, with a visible scrolling instruction. Downloaded summary contained BOM, generated codes and no names/contacts/credentials. Native-reader and full accessibility acceptance are not claimed.

Evidence: [desktop row errors](evidence/stage5b/stage5b-errors-desktop.png), [mobile row errors](evidence/stage5b/stage5b-errors-mobile.png), [desktop preview](evidence/stage5b/stage5b-preview-desktop.png), [mobile completion](evidence/stage5b/stage5b-complete-mobile.png). The preview used a separate disposable database and temporary random credentials; cleanup status is recorded below. No real child data, external messages, commit or deployment.

## Files and remaining review

New files: import service, ImportJob model, import forms, migration 0006, upload/preview/row templates, CSV tests and this report. Integration changes: academic routes/service/guardian review, model registry/profile contacts, audit allowlist, runtime grants, maintenance CLI, academic navigation/CSS, architecture/decision/planning/traceability records.

Review gate: approve the technical CSV increment and arrange native Khmer review, school duplicate/verification/retention procedures and operational cleanup scheduling before live use. Global write serialization is conservative; production-scale load and independent security review remain future work. Full account-to-existing-profile linking/editing and other academic lifecycle requirements retain their prior limitations; CSV does not extend identity permissions or implement those separate workflows.

Preview cleanup: completed: loopback preview stopped, its disposable PostgreSQL cluster/key directory removed, temporary credentials deleted and browser closed. Only synthetic screenshots and test fixtures remain..
