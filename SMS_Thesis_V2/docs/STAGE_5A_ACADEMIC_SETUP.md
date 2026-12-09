# Stage 5A — Academic setup and enrollment

Implemented and locally verified on **03 December 2026**. This increment ends at review; it does not approve school policy, complete G2 or deploy the system.

## Decisions and architecture mappings

The user selected **“K–12 plus course calendars; defer course enrollment (Recommended)”** in response to the ARCHITECTURE §7.7 schema question. `short_course` Term calendars can therefore be created, including overlapping calendars, but short-course classes/intakes/enrollment, course assessments and grading remain deferred. No course-specific tables or dependencies were introduced.

Earlier explicit decisions to follow the architecture models and restrict super admins to identity/security remain in force. Every academic route requires `academic_admin`; `super_admin`, teacher, student and parent are denied. The historical prompt's combined administrator decorator is not adopted. The approved mappings are:

| Requested shorthand | Implemented contract |
|---|---|
| GradeProgram | GradeLevel, immutable Curriculum versions and CurriculumSubject offerings |
| Subject default coefficient / maximum | No global fields; coefficients belong to versioned PolicySubject and maxima to Assessment. Their configuration UI belongs to the grading stage |
| Student/teacher/parent user IDs | Separate StudentProfile, TeacherProfile and GuardianProfile IDs; optional compatible login account links |
| Term.is_locked | Existing status lifecycle; published, locked and archived terms are read-only |
| Delete | Reference `is_active=False` plus UTC `deleted_at`, or domain archive status; no hard-delete route |
| Transfer ended_at=now() | Asia/Phnom_Penh effective date D; old `[start,D)`, new `[D,end)` in one transaction |
| ParentStudent | Verified GuardianLink with recorded authority, fresh step-up and revocation |

Minimal profile registration is included so new accounts can participate without raw SQL: stable school code, Khmer/optional English name and optional existing compatible active login. It creates no credentials, account roles or school contact/demographic fields. Full profile maintenance, account reassociation, withdrawal, progression and teaching-assignment management remain later work. Academic eligibility follows the active school profile independently of account activation. A homeroom teacher must have an active profile and, when linked, an active compatible teacher account.

## Routes and workflow

The blueprint now uses `/admin/academic`; `/dashboard` resolves academic admins to `/admin/academic/dashboard`, superseding `/academic/dashboard`.

| Routes | Behavior |
|---|---|
| GET `/dashboard` under the prefix | Setup, profile-registration and guardian-access navigation |
| GET `/<resource>`; GET/POST `/<resource>/new`; GET/POST `/<resource>/<id>/edit` | Resource allowlist: `years`, `terms`, `grades`, `curricula`, `subjects`, `classrooms`, `classes`; 25-record directory pagination, bounded code/name search, server validation and optimistic versions |
| GET/POST `/profiles/<kind>/new` | Minimal registration for `students`, `teachers`, `guardians`; existing login choice is optional and role compatible |
| GET/POST `/curricula/<id>/subjects/new` | Add an active subject to an unreferenced curriculum version; referenced versions require a new curriculum |
| GET `/classes/<id>` | Paginated dated roster including previous transferred segments |
| GET/POST `/classes/<id>/enroll` | Active profile, editable K–12 term, interval-overlap and room/class capacity checks |
| GET/POST `/enrollments/<id>/transfer` | Explicit date/destination confirmation; same term and exact curriculum; atomic close/create |
| GET `/parent-links`; GET/POST `/parent-links/new` | Relationship history and verified-school-reference preparation; pending links grant no access |
| GET/POST `/parent-links/<id>/<expected_version>/<operation>` | `verify` or `revoke`, exact version/operation-bound step-up and explicit confirmation; pending links can also be cancelled through revoke |

Parameterized routes declare object policies before rendering or step-up. Collection queries accept only the fixed resource map, and services reauthorize the current actor inside their transaction. Unknown, forged and oversized identifiers fail closed. Unsafe requests use CSRF; forms validate bounded strings, choices, integers and dates; templates escape values. The existing private headers/CSP, MFA phases and session limits remain unchanged.

Year changes select the current year atomically, unsetting/auditing the previous current year in the same transaction. Dates in forms and displayed rosters include the last shown day; storage remains end-exclusive. Invalid, overlapping K–12 or out-of-year term dates are rejected. Year/term identity and boundaries remain immutable under the existing database contract, including while unlocked; names and permitted lifecycle fields can change. Closed/archived years and published/locked/archived terms cannot be reopened by this UI. Term locking/publication/correction is not silently introduced.

Grades, subjects, rooms and curriculum references can be soft archived/restored when dependencies permit it. Referenced codes, curriculum identity and historical offerings are preserved. The service refuses archival of references used by non-archived classes and metadata edits that would rewrite locked-term context. A class cannot archive while active placements or assignments remain. The existing conservative database rule also prevents shrinking historical class capacity. New class forms require a default classroom; the existing nullable room schema is retained for earlier records.

## Enrollment, concurrency and history

All academic writes use the existing `sms:domain-write` transaction advisory lock before row locking/rechecks. Capacity is computed over every intersecting enrollment segment, including transferred/completed history, using dated start/end boundaries. It is not a count of rows whose status happens to be active today. The applicable limit is the smaller of class maximum and default-room capacity. A boundary date shared by an old end and a new start is adjacent, not overlapping. PostgreSQL guards independently reject overlapping placements, class overcapacity and historical eligibility changes.

A transfer rechecks source version, student eligibility, both sections/terms, exact curriculum equality and destination occupancy. The date must fall inside the original placement after its first date. It shortens the old segment and marks it transferred, inserts the new active segment, then audits both. Scores and attendance keep their original enrollment references. A date that would invalidate any existing score or attendance record, including drafts, is rejected. Full destinations, stale versions, incompatible curricula, locked terms or audit failures leave both placements unchanged. No score conversion, cross-stream reconciliation or timestamp-based history rewrite occurs.

## Guardian authority and audit

Preparation records the guardian/student profile pair, bilingual relationship and a bounded opaque school verification reference. It rejects a pair already pending or active. The checkbox records an administrator attestation; it does not prove or approve the school's verification procedure. No identity document copy is collected. Verification/reference details are displayed only in the academic workspace, not in general audit payloads.

The confirmation route opts into the reviewed GET-to-POST step-up pattern. Proof binds the exact endpoint, link ID, row version and operation; the service rechecks live role/session/proof/state and profile eligibility on execution. Five-minute expiry, cross-operation proof and stale versions are denied. The GET does not mutate authority or replay a POST. Verification sets the academic verifier and UTC verification time. Revocation keeps all prior evidence and sets revoked status/time; existing parent sessions lose ABAC access on their next authorization check. Cancelling a pending link grants no access and allows a later new verified record.

Domain and audit writes share one transaction through `log_audit(session=store)`. New allowlists record setup metadata, reference IDs, enrollment intervals/status and authority state. Student/teacher/guardian names, birth dates, contact details, raw verification references and credentials are omitted from these audit payloads. The super-admin viewer still redacts academic payloads; this stage grants it no academic read permission. Read events exclude search text.

## Migration and setup

Revision **0005** follows 0004. It adds `ClassSection.name_kh` and optional `name_en`, backfills the Khmer display name from the existing class code without modifying historical row versions/timestamps, and adds setup integrity triggers for editable/current years, term archival, effective active curricula, homeroom eligibility, stable reference/class codes and active subject offerings. Earlier migration files and dependency pins are unchanged. No new table, extension or broader runtime privilege is added.

The owner-only migration temporarily disables user triggers on `class_sections` inside the migration's table-locking transaction solely for the label backfill, then re-enables them. Runtime cannot do this. Empty migration lifecycle and metadata parity are tested. Populated earlier data survives upgrade. Downgrade refuses class labels that would be lost; use reviewed forward repair for such data.

Before running the updated app, use the existing owner-only upgrade process in [Stage 2](STAGE_2_MODELS.md), then reapply `scripts/apply_runtime_grants.sql`. Keep the runtime URL on `sms_app_user` and configure the external MFA key ring from [Stage 3B](STAGE_3B_AUTHENTICATION.md). Log in as an academic admin, complete MFA, then use Overview → year/terms → grade/curriculum/subjects/offerings → classroom → profiles → classes → enrollment. Register school profiles before selecting them for homeroom, enrollment or guardian authority. Actual school rules remain unapproved demonstration inputs under D-03/D-07/D-09/D-10.

## Verification and evidence

Environment: Python 3.12.12, PostgreSQL 18.7, macOS arm64 and the existing pinned packages. Tests create socket-only disposable clusters and exercise `sms_app_user`; no external database or real child data is used.

```bash
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q --tb=short
.venv/bin/python -m pip check
.venv/bin/python -m compileall -q app migrations tests
ruff check app/blueprints/admin_academic.py app/forms/academic.py app/services/academic_service.py app/services/enrollment_service.py app/services/audit_service.py app/security/step_up.py app/models/enrollment.py migrations/versions/0005_academic_setup.py tests/test_admin_academic.py tests/test_authentication.py tests/test_migrations.py
```

Observed result: **407 passed, zero skipped, 46.12 seconds**, compared with the 373-test baseline. This adds 32 academic workflow cases and two migration cases. Dependency consistency, compilation and lint passed. The broader ordering exposed an existing test-fixture issue: lazily importing the step-up clock after monkeypatching could preserve a previous test's clock. Importing it before patching fixes teardown isolation; application timeout rules were not weakened. Intermediate failed runs are not acceptance evidence.

| Requirement / test area | Verified evidence |
|---|---|
| FR-07–09; NFR-03/06/12 | Current-year switch, contained/overlapping calendars, separate course-calendar acceptance, bilingual K–12 class creation, active teacher/room/curriculum checks, immutable identity, archival restrictions, stale edits and malformed input |
| FR-10/11 partial; NFR-04/07 | Minimal profile registration with optional compatible login, UTF-8 names, no names in profile audit payloads; full profile/teacher lifecycle remains pending |
| FR-11; FR-04/05; NFR-01–05 | Pending authority grants no access; exact password/TOTP proof, explicit confirmation, replay/stale/expiry/cross-operation denial, immediate live-parent revocation and atomic audit failure |
| FR-12/13; NFR-05/06/12 | Two concurrent requests for the final seat accept one, ended segments still consume dated capacity, adjacent dates accepted, transfer preserves score/attendance references, full/historically inconsistent destination rolls back |
| FR-04/05; NFR-02/11/14 | Wrong-role GET/POST matrix includes super admin, pending-MFA denial, CSRF, bounded object IDs, audit rollback, real runtime privileges, migration parity/lifecycle and populated history |

Browser inspection used connected Playwright because the Browser skill's required Node execution tool was unavailable, with a separate disposable database and random synthetic credentials. Verified login/MFA → class enrollment → transfer → old/new roster date boundaries, plus guardian preparation → password/new TOTP → explicit confirmation → active relationship. An idle preview session expired during the pause and required sign-in again. At 360px and 640px the inspected screens had no horizontal overflow; desktop was checked at 1280px. Local Khmer font loading, displayed names and keyboard Space on the confirmation checkbox were checked. The remaining unrelated browser resource issue is the existing missing favicon (404).

Visually reviewed synthetic evidence: [mobile roster](evidence/stage5a/roster-mobile.png), [desktop transfer history](evidence/stage5a/transfer-history-desktop.png), [mobile guardian confirmation](evidence/stage5a/guardian-confirm-mobile.png), [desktop verified relationship](evidence/stage5a/guardian-active-desktop.png). No passwords, TOTP seeds or real identities appear in these images. Native-reader Khmer review, full bilingual labels, assistive-technology/contrast testing, actual 200% zoom, production HTTPS/proxy behavior and load benchmarks remain manual verification; no conformance claim is made.

## Files and remaining review gate

Changed implementation: academic blueprint; `forms/academic.py`; `services/academic_service.py` and `enrollment_service.py`; audit allowlists; step-up's exact confirmation allowlist; class labels and migration 0005; academic templates/CSS. Tests add `test_admin_academic.py`, migration cases, updated dashboard routing and deterministic clock-fixture setup. Architecture, README, decision register, planning checkpoints and requirement traceability record this result.

Selection lists are bounded to 1,000 entries and directories to 25 rows/page; larger datasets need reviewed searchable selection controls. The conservative global write lock remains and throughput is unmeasured. Existing archival rules deliberately reject unresolved dependencies; this stage does not add end-of-term completion, publication/correction or bulk lifecycle actions to bypass those rules. Full profile editing, teaching assignments, official academic-policy validation, course enrollment and complete G2 remain deferred. No dependency change, real data, external messages, commit or deployment was made. The repository has no initialized Git history.
