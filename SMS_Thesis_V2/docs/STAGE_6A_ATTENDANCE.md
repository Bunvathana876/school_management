# Stage 6A — Teacher attendance and academic amendments

04 December 2026 · Implemented technical increment; school acceptance remains pending.

## Scope and decisions

This increment implements the teacher timetable/attendance slice of FR-18–22 and FR-31, with FR-03–05 authorization, fresh authentication and atomic audit. Supporting verification covers NFR-03–07, NFR-11/12/14. The user explicitly retained ARCHITECTURE.md: **unmarked initially**, an explicit reviewable Mark all present action, the grace window measured from **scheduled lesson end**, and frozen-policy calculation rules. The user selected an **existing frozen term policy prerequisite**, without adding policy setup/freezing. The earlier academic-admin-only correction decision remains in force; super admins cannot read or change attendance.

This does not approve D-04/D-08 school policy, complete G3, implement grading or add dependencies. Accounts remain separate from StudentProfile/TeacherProfile; dated enrollments and assignments establish eligibility. No real school data, external database, credentials, messages, commits or deployment are involved.

## Teacher workflow

**Today & schedule** shows only the teacher's own dated assignments, a Monday–Sunday week, today's highlight and attendance links. The roster is loaded for a particular slot/date, using enrollment intervals rather than current enrollment status. A transfer, completion or later profile archival does not erase a historically eligible student. Names are limited to the school code and Khmer/English display names; contact information is not projected into the roster.

Opening attendance requires an explicit attestation that the lesson is held and is not a holiday/cancelled occurrence. It creates a draft occurrence and unmarked records atomically. Wrong weekday, future date, lessons before their scheduled start, other teachers, inactive assignments and closed terms fail validation. A compatible frozen policy is required. Opening again is idempotent; if an eligible student has joined an existing draft's dated roster, explicit reconfirmation adds an unmarked row and increments its version.

The mobile form offers Present, Absent, Late and Excused, with an optional bounded remark. Mark all present changes the form for review; it does not save or submit. It works with local JavaScript and has a server-side preview fallback. Drafts may remain unmarked. Submission requires every eligible student to have an explicit mark and a reviewed-roster checkbox. Missing, duplicate, foreign or stale record IDs/versions fail; no partial marks are saved. Names and remarks are escaped. UI guidance excludes diagnoses and other sensitive information from free text.

The frozen policy's `edit_window_hours` controls the deadline. With the requested 48-hour rule, edits are accepted strictly **before** `scheduled_end_at + 48 hours` and denied at that instant. Submitted attendance can be corrected by its teacher within the window; it cannot return to draft. Term closure, cancellation or explicit session locking overrides the time allowance. Deadline locking is evaluated on every read/write; no scheduler silently updates stored `submitted` rows to `locked`. The database also rejects edits to submitted original marks after its actual-clock deadline. An expired incomplete draft remains excluded and flagged; administrative recovery of incomplete drafts is not exposed in this increment.

## Academic amendment workflow

An academic administrator selects **Attendance**, opens a finalized expired/locked session in an **open, unpublished term**, and prepares a changed mark/remark with a mandatory 10–500-character reason. The immutable server proposal contains the exact original/effective values, record/session versions, prior amendment, initiator/auth version and 15-minute expiry. A creator may have at most five live pending proposals.

Confirmation requires the existing `@step_up_required()` flow: password/TOTP proof bound to this session, operation and exact proposal, followed by an explicit confirmation POST with CSRF. Permissions, term state, expiry, source versions and latest applied amendment are checked again under the domain transaction lock. A repeated/concurrent confirmation is idempotent. Stale competing proposals fail. The accountable creator performs fresh confirmation; an independent second reviewer is **not** implemented or claimed.

Applying creates an immutable amendment overlay: the original AttendanceRecord is untouched, the previous amendment chain is retained, and reads/calculations use the latest applied correction. The detail screen displays the effective mark and expandable preserved original; earlier amendment rows remain stored, without a full revision-history browser. Pending proposals never affect rates. PostgreSQL rejects proposal mutation, applied-history updates and hard deletion. Future reports/publication must consume the effective amendment layer, not aggregate raw AttendanceRecord alone.

Domain changes and allowlisted audit events share one transaction. Audit failure rolls back the entire operation. Audit includes IDs, before/after effective status, correction reference, remark-presence flags and the required reason; it excludes remark contents, names, credentials and complete student payloads. Required read audit is written before releasing rosters and summaries. This is an amendment to expired attendance within an open term; **published or locked term correction is blocked** until publication revision support can preserve issued snapshots.

## Rates and frozen policy prerequisite

`calculate_student_attendance(student_id, term_id)` executes under a current authorized session. Academic administrators receive per-subject and overall totals; teachers receive only their own dated assigned lessons, including in the overall value. Student/parent portal routes are not added.

Count only submitted/locked, eligible held sessions whose scheduled end has passed. Present and late each contribute one attended session. Denominator = present + late + absent, plus excused only when the frozen policy includes it. Overall is calculated from summed counts, not the mean of subject percentages. Decimal arithmetic and explicit ROUND_HALF_UP produce two display decimals; the warning comparison uses the unrounded value and frozen threshold. Zero denominator is N/A. Missing expected sessions, drafts, cancellations and incomplete/provenance issues are separately reported; missing data never silently becomes absence or a complete attendance record.

The selected policy must be frozen and belong to the term, with integer `edit_window_hours` in 1–8760, boolean `include_excused`, and `late_weight=1` for the specified present-plus-late formula. The existing seed's **draft** demo `late_weight="0.5"` remains unchanged; it is not a compatible attendance policy. This workflow clearly blocks missing/incompatible policies, rather than inventing, freezing or rewriting one. Tests and browser preview use an explicitly synthetic complete compatible frozen policy. Actual rule approval and policy setup/freezing remain separate work.

There is no CalendarEvent/holiday-management workflow yet. The teacher must explicitly confirm the lesson is held; cancelled stored sessions are rejected/excluded, while missing recurrence occurrences are data-quality warnings. Automatic holiday exclusion and correction of cancellation history are deferred. Roster and weekly views are bounded at 500; summaries bound slot/enrollment segments at 1,000. These are safety limits, not performance certification.

## Routes

| Route | Access and behavior |
|---|---|
| GET `/teacher/dashboard`, `/teacher/schedule?week=YYYY-MM-DD` | Teacher's own weekly lessons and today |
| GET/POST `/teacher/attendance/<slot_id>?date=YYYY-MM-DD` | Own dated slot; open, draft, explicit mark-all preview, submit/reviewed correction |
| GET `/teacher/attendance/summary/<student_id>/<term_id>` | Teacher's own subject/assignment scope |
| GET `/admin/academic/attendance` | Academic admin, paginated session directory |
| GET `/admin/academic/attendance/<session_id>` | Academic admin, effective and original marks |
| GET/POST `/admin/academic/attendance/records/<record_id>/correction` | Academic admin, prepare immutable proposal |
| GET/POST `/admin/academic/attendance/corrections/<correction_id>/confirm` | Proposal creator, exact-action fresh authentication and explicit apply |
| GET `/admin/academic/attendance/students/<student_id>/<term_id>` | Academic admin, per-subject/overall summary |

Every route declares its role and object scope where applicable. Services independently reauthorize current state under the PostgreSQL transaction/write lock. `can_teacher_manage_slot()` is enforced for reading, opening and marking. No new public or pending-authentication endpoint is added. Unsafe methods use CSRF; the attendance editor only permits local scripts/connects through CSP.

## Migration and operations

Revision **0008** follows 0007. It adds nullable `AttendanceSession.grading_policy_id`, its index/FK, and `correction_requests` with source-version/prior-amendment provenance, bounded JSONB, expiry and review constraints. It replaces attendance guards and adds term-policy pinning and correction immutability guards. A term's selected policy cannot change once policy-bound attendance exists; a separately reviewed migration/version workflow is needed for any later recalculation.

Upgrade does **not** backfill old attendance with an assumed policy. Existing rows retain NULL provenance and fail closed for marking/correction/counting until reviewed repair. New application-created sessions require the exact frozen policy. Legacy/direct database fixtures may still create drafts without a policy; submission/locking requires one. PostgreSQL preserves source identity, complete submission, dated eligibility, finalized mark deadlines and correction history; per-human RBAC, held confirmation and all draft-write deadlines remain application responsibilities under the shared restricted runtime role.

Drain workers and use the existing separate migration-owner process:

```bash
# SMS_MIGRATION_DATABASE_URL belongs only to the migration process.
# Runtime DATABASE_URL must identify sms_app_user.
.venv/bin/flask --app run db upgrade
```

Revision 0008 grants runtime SELECT/INSERT/UPDATE on the new table and USAGE/SELECT on its sequence; DELETE/TRUNCATE and public function execution remain denied. Existing runtime-grant reapplication already includes correction_requests. Audit rows remain immutable. No previous migration was edited. Downgrade refuses any correction history or policy-bound attendance; empty downgrade restores the original guard. Use reviewed forward repair for populated history. Migration tools need exclusive DDL locks: workers/read transactions must be drained. An older CSV downgrade test was corrected to release its fixture read transaction before DDL; no application guard was weakened.

## Verification

Final command results and screenshots are recorded in [evidence](evidence/stage6a/test-results.txt). The new PostgreSQL module contains **45 attendance cases**. Focused attendance, CSV-regression and migration run: **126 passed, zero skipped, 37.85 seconds**. **Full regression: 563 passed, zero skipped, 97.79 seconds.**

```bash
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q --tb=short -o faulthandler_timeout=60
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q tests/test_attendance_workflow.py tests/test_csv_import.py tests/test_migrations.py --tb=short -o faulthandler_timeout=60
.venv/bin/python -m compileall -q app migrations tests
.venv/bin/python -m pip check
```

Python 3.12.12 / PostgreSQL 18.7; disposable socket-only clusters; migrations with owner and runtime operations with sms_app_user. Cases cover explicit opening/unmarked/defaults, draft/submit/edit, exact deadline boundaries, CSRF and foreign objects/roles, future/wrong-weekday/closed state, transfer dates and archival, stale/duplicate/foreign marks, roster refresh, XSS, frozen policy absence/incompatibility, cancelled/draft/finalized rates, excused policies and Decimal totals, amendment chaining/expiry/stale base, concurrent open/save/apply, audit redaction and rollback, real PostgreSQL guards/privileges, legacy upgrade, downgrade refusal and metadata parity. Existing identity/session/MFA suites are included in full regression.

Scoped Ruff, compilation and dependency checks passed. The evidence file records the exact lint file list and full changed-file inventory. Prior repository-wide lint findings remain outside this increment; no repository-wide lint or branch-coverage claim is made. Source review covered route/object authorization, transaction and audit boundaries, proposal binding, history constraints and migration guards. No unresolved critical/high defect was identified in that scoped review; independent security review remains pending.

Synthetic browser verification used the connected Playwright fallback after the Browser skill's required execution tool was unavailable. Teacher sign-in → today's class → held attestation → three unmarked students → explicit Mark all present → change one to Late → save draft → review and submit was exercised at 390px. The expired lesson displayed its deadline lock with no submit action. Academic sign-in/MFA → prepare Present-to-Absent amendment → password/TOTP step-up → exact confirmation → effective Absent with original Present retained → summary showed 50.00% (one late, one absent), the 80% warning and missing-session warnings. Width checks passed at 360px and 768px; desktop reviewed at 1440px. A keyboard Tab showed a visible focus outline. Local Khmer text rendered without observed clipping. Screenshots preserve synthetic data only; no authenticator or credential screens are retained. The preview was loopback-only with disposable database/key material. A favicon 404 was observed; no attendance JavaScript failure was observed.

- [Teacher week, desktop](evidence/stage6a/schedule-desktop.png)
- [Unmarked roster, mobile](evidence/stage6a/unmarked-mobile.png)
- [Submitted roster, mobile](evidence/stage6a/submitted-mobile.png)
- [Expired lesson, mobile](evidence/stage6a/locked-mobile.png)
- [Exact correction review, desktop](evidence/stage6a/correction-review-desktop.png)
- [Applied correction and original, desktop](evidence/stage6a/correction-applied-desktop.png)
- [Scoped rates and missing-data warnings, mobile](evidence/stage6a/summary-mobile.png)

Native Khmer terminology review, full translation, 200% zoom/screen-reader/contrast audit, school workflow acceptance, load/branch-coverage measurement, holiday integration, expired incomplete-draft recovery, independent correction review and publication revision remain unverified or unimplemented as described above. No full accessibility, security certification, production readiness or complete G3 claim is made. This increment stops at the requested review gate.
