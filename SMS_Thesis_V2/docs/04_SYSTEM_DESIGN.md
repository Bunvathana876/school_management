# 04 | System design
**Version 2.0 • Logical design, proposed • No production database has been migrated.**

**Stage 6C checkpoint (05 December 2026):** [Publication/report implementation and evidence](STAGE_6C_REPORTS.md) records revision 0010, user-approved initial publication snapshots, creator-bound fresh-auth confirmation, whole-term readiness and atomic locking, private individual/class ZIP downloads, and scoped student/guardian report lists. All reports remain Sample / Demonstration; short-course support is an offline template only. Full regression: 646 passed; final focused run: 81 passed, both zero skipped, with 46 publication/report cases and synthetic PDF/mobile evidence. Published corrections, official school approval, broader family portals and complete G4 remain pending. Earlier checkpoints are historical.

**Stage 6B checkpoint (04 December 2026):** [Grading implementation and evidence](STAGE_6B_GRADING.md) records revision 0009, user-approved versioned policy setup/freezing, common assessments, owned draft/submitted gradebooks, review/return, immutable submitted-score amendments and unpublished Decimal/cohort/rank previews. Full regression: 612 passed; final grading/migration/IDOR check: 85 passed, both zero skipped. The new module has 50 tests. Short-course support is a pure calculation helper only. Official policy approval, selected-policy replacement, approved/published revisions, reports, portals and complete G4 remain pending. Earlier checkpoints are historical.

**Stage 6A checkpoint (04 December 2026):** [Attendance implementation and evidence](STAGE_6A_ATTENDANCE.md) records revision 0008, own-teacher weekly/mobile rosters, explicit unmarked draft/reviewed submission, scheduled-end deadline checks, creator-bound fresh-auth academic amendments and scoped finalized Decimal rates. The user retained architecture rules and required an existing compatible frozen policy; no policy setup/freezing or role expansion was added. Full PostgreSQL regression: **563 passed, zero skipped**; 45 new attendance cases plus synthetic desktop/mobile evidence. Holiday/calendar integration, expired incomplete-draft recovery, publication revisions, policy/school acceptance and complete G3 remain pending. Earlier checkpoints are historical.

**Stage 5C checkpoint (04 December 2026):** [Timetable implementation and evidence](STAGE_5C_TIMETABLE.md) records revision 0007, global actual-occurrence teacher/room/class conflicts, live feedback, future revisions/ending, and audited academic-admin class/teacher print/CSV views. FR-17 has automated PostgreSQL and synthetic browser evidence; FR-14 has explicit dated assignment creation/listing only. Existing role separation and history rules remain in force. Calendar/cancellation (FR-16), teacher portal (FR-18), broader assignment lifecycle and full G2/G3 remain pending; this requested increment does not approve school calendar policy. Earlier checkpoints are historical.

**Stage 5B checkpoint (03 December 2026):** the user explicitly authorized CSV onboarding and selected independent profiles/non-secret summaries with every row valid. Migration 0006 and [CSV verification evidence](STAGE_5B_CSV_IMPORT.md) cover FR-36, pending guardian import and existing identity/enrollment boundaries. UTF-8 BOM, bounded creator-owned previews, commit revalidation, capacity/duplicate races, atomic audit and expiry cleanup are implemented. Full G1/G2, native-reader review and other P1 modules remain pending. Earlier checkpoints are historical.

**Stage 5A checkpoint (03 December 2026):** academic-admin setup, minimal independent profile registration, K–12 classes/dated enrollment/transfers and verified guardian authority are implemented. Revision 0005 and [407-test/browser evidence](STAGE_5A_ACADEMIC_SETUP.md) cover FR-07–13 and retained FR-03–05 boundaries. Super admins remain identity/security only. The user selected K–12 plus short-course calendars and deferred course enrollment. Full profile editing, withdrawal/progression, teaching assignments, academic-policy approval and full G2 remain pending. Earlier checkpoints are historical.

**Stage 4 checkpoint (03 December 2026):** super-admin account search/provisioning, soft deactivation/reactivation, role changes, controlled one-use password reset, action-bound step-up confirmation and redacted read-only audit are implemented. Revision 0004 and [verification evidence](STAGE_4_SUPER_ADMIN.md) cover the FR-01–06 identity slice and FR-30 security home. The prior identity/security-only decision excludes global academic thresholds and term controls. School verification/delivery policy, lost-authenticator recovery, localized UX and complete G1 remain open. Earlier checkpoints describe their historical scope.

**Stage 3B checkpoint (03 December 2026):** authentication/MFA routes, encrypted secrets with external versioned keys, shared throttling, session rotation/revocation, action-bound step-up and five role landing pages are implemented. Revision 0003 and [observed verification/setup](STAGE_3B_AUTHENTICATION.md) cover FR-02–05 and relevant NFRs. Recovery/account administration, academic dashboards and complete G1 remain outside this increment. Earlier checkpoints below describe their historical scope.

**Stage 1 implementation note (03 December 2026):** foundation/config/extensions and role scripts are implemented and tested without any domain schema. The explicit user request selects psycopg2-binary instead of the originally proposed psycopg 3 driver. See [Stage 1 evidence](STAGE_1_FOUNDATION.md); the remaining logical design is proposed.

**Stage 2 implementation note (03 December 2026):** the user selected ARCHITECTURE.md models over the simplified request. Revision `0001` implements 26 account/profile, reference, enrollment/schedule/attendance/grading and audit/catalog tables. [Stage 2 mappings and evidence](STAGE_2_MODELS.md) reconcile names, business versions, settings keys, deferred publication pointers and the conservative statement-level transaction lock. Use the architecture tree for actual filenames; the illustrative tree/ERD below remains the larger target. No identity or academic HTTP workflow is enabled.

**Stage 3A checkpoint (03 December 2026):** Stage 3A now implements the server-session guard, route metadata, RBAC/step-up checks, object policies and request audit. Revision 0002 adds AuthSession; the user reaffirmed super-admin identity/security-only access. Credential/MFA handlers and academic workflows remain deferred. See [scope and evidence](STAGE_3A_SECURITY.md).

## 1. Architecture and design decisions
Use a modular monolith. One Flask application, one PostgreSQL database, Jinja templates and Bootstrap 5 with small progressive enhancement JS. The business domain is not distributed; transactions need consistency across academic records and audit. Separate presentation, request security, policies, services and persistence. Do not introduce React, microservices, queues or Redis unless a documented requirement justifies them. A server-side session table in PostgreSQL supports revocation without a separate cache. Keep the role model simple (one role per account in MVP).

```mermaid
flowchart LR
 subgraph Clients
   SA[Super admin]
   AA[Academic admin]
   T[Teacher]
   S[Student]
   P[Guardian]
 end
 SA & AA & T & S & P -->|HTTPS| N[Nginx TLS reverse proxy]
 N --> G[Gunicorn non-root app]
 G --> F[Flask factory / Blueprints]
 F --> A[Authentication + request security]
 A --> O[Role + object policies]
 O --> B[Domain services and transactions]
 B --> D[(PostgreSQL restricted runtime role)]
 B --> R[WeasyPrint local report renderer]
 M[Operator migration job] -->|Owner role, separate credentials| D
 K[Restricted backup operator] -->|Encrypted backup / restore drill| D
```

The five-gate design adapts the original playbook to a practical application; it is **Zero Trust-inspired**, not independently assessed NIST compliance. NIST SP 800-207 informs resource-centric least privilege; OWASP ASVS informs application verification. See 11 for references.

## 2. Technology choices and repository structure
| Layer | Proposed technology | Reason and boundary |
|---|---|---|
| Runtime | Python 3.12+; compatible pinned versions | Familiar maintainable ecosystem; verify runtime compatibility before pinning |
| Presentation | Jinja2, Bootstrap 5, JS, Flask-Babel, local Noto Sans Khmer font | Simple responsive UI, no build SPA dependency; verify Khmer shaping in PDF |
| Web | Flask factory and Blueprint pattern; Flask-Login optional identity helper, Flask-WTF CSRF | Authentication/session revocation must be explicit; not provided by helper alone |
| Database | PostgreSQL 18+ target (18.7 tested for Stage 1), SQLAlchemy 2.x, Alembic/Flask-Migrate, psycopg2-binary per explicit Stage 1 request | FK, numeric precision, transactional locking; full schema/features remain planned |
| Identity | Werkzeug scrypt or vetted Argon2id; PyOTP; encrypted TOTP secrets | No custom cryptography; secrets key outside database |
| PDF | WeasyPrint, Pango/HarfBuzz and local licensed fonts | Render from snapshot, no arbitrary network fetch |
| Tests | Pytest, PostgreSQL integration tests, optional Playwright for E2E | Unit tests fast; DB constraints tested on real DB |
| Deploy | Docker Compose, Nginx, Gunicorn; GitHub Actions CI | Simple single server; separate migration, runtime and backup identities |

Target tree (not all files exist in starter):
```text
app/
  __init__.py           # create_app(config); extensions; guards; blueprints
  config.py             # dev/test/demo/live; validated required settings
  extensions.py         # db, migrate, CSRF, login manager, babel
  cli.py                # seed synthetic fixtures, provision initial admin safely
  models/               # identity.py, academic.py, enrollment.py,
                        # scheduling.py, attendance.py, grading.py, audit.py
  security/             # sessions.py, decorators.py, policies.py, step_up.py
  services/             # rules.py (starter), identity.py, academic.py,
                        # enrollment.py, scheduling.py, attendance.py,
                        # grading.py, publication.py, reporting.py, audit.py
  blueprints/           # auth.py, super_admin.py, academic_admin.py,
                        # teacher.py, portal.py
  templates/            # base, auth, role pages, errors, reports
  static/               # css, js, local fonts with licenses
migrations/             # revisioned migrations
scripts/                # privilege bootstrap, backup, restore, seed
nginx/                  # TLS proxy configuration
tests/                 # unit, integration, E2E, fixtures (no real child records)
docs/                   # SRS, design, decisions, traceability, sprint evidence
wireframes/             # static clickable mockups, not application routes
```

## 3. Logical ERD
Names are proposed; use snake_case table names and PascalCase models. Crow's foot relationships are conceptual; table-level keys and constraints below govern implementation.

```mermaid
erDiagram
 USER ||--o{ AUTH_SESSION : has
 USER o|--o| STUDENT_PROFILE : login_for
 USER o|--o| TEACHER_PROFILE : login_for
 USER o|--o| GUARDIAN_PROFILE : login_for
 GUARDIAN_PROFILE ||--o{ GUARDIAN_LINK : authorized
 STUDENT_PROFILE ||--o{ GUARDIAN_LINK : linked
 ACADEMIC_YEAR ||--o{ TERM : contains
 GRADE_LEVEL ||--o{ CURRICULUM : supports
 CURRICULUM ||--o{ CURRICULUM_SUBJECT : offers
 SUBJECT ||--o{ CURRICULUM_SUBJECT : referenced
 TERM ||--o{ CLASS_SECTION : contains
 CURRICULUM ||--o{ CLASS_SECTION : follows
 CLASSROOM o|--o{ CLASS_SECTION : default_room
 TEACHER_PROFILE o|--o{ CLASS_SECTION : homeroom
 STUDENT_PROFILE ||--o{ ENROLLMENT : placed
 CLASS_SECTION ||--o{ ENROLLMENT : hosts
 STUDENT_PROFILE ||--o{ PROGRESSION : progresses
 ACADEMIC_YEAR ||--o{ PROGRESSION : from_year
 TEACHER_PROFILE ||--o{ TEACHING_ASSIGNMENT : teaches
 CLASS_SECTION ||--o{ TEACHING_ASSIGNMENT : assigned
 CURRICULUM_SUBJECT ||--o{ TEACHING_ASSIGNMENT : subject
 TEACHING_ASSIGNMENT ||--o{ TIMETABLE_SLOT : schedules
 CLASSROOM ||--o{ TIMETABLE_SLOT : occupies
 TERM ||--o{ CALENDAR_EVENT : has
 TIMETABLE_SLOT ||--o{ ATTENDANCE_SESSION : occurrence
 ATTENDANCE_SESSION ||--o{ ATTENDANCE_RECORD : records
 ENROLLMENT ||--o{ ATTENDANCE_RECORD : eligible
 TERM ||--o{ GRADING_POLICY : versions
 GRADING_POLICY ||--o{ POLICY_SUBJECT : defines
 CURRICULUM_SUBJECT ||--o{ POLICY_SUBJECT : configured
 POLICY_SUBJECT ||--o{ ASSESSMENT : includes
 TEACHING_ASSIGNMENT ||--o{ GRADEBOOK : submits
 GRADEBOOK ||--o{ STUDENT_SCORE : contains
 ASSESSMENT ||--o{ STUDENT_SCORE : evaluates
 STUDENT_PROFILE ||--o{ STUDENT_SCORE : receives
 ENROLLMENT ||--o{ STUDENT_SCORE : eligibility
 STUDENT_PROFILE ||--o{ TERM_RESULT : revisions
 TERM ||--o{ TERM_RESULT : result_for
 GRADING_POLICY ||--o{ TERM_RESULT : frozen_policy
 TERM_RESULT ||--o{ TERM_RESULT_SUBJECT : contains
 CLASS_SECTION ||--o{ TERM_RESULT : cohort
 TERM ||--o{ RESULT_PUBLICATION : batch
 RESULT_PUBLICATION ||--o{ TERM_RESULT : publishes
 USER o|--o{ AUDIT_LOG : actor
 USER ||--o{ CORRECTION_REQUEST : initiates
 TERM ||--o{ CORRECTION_REQUEST : affects
```

### 3.1 Conventions
- UUID or bigint identity PK, choose once (proposal bigint generated identity; authorization never depends on unguessability). Stable human codes separate and unique; use DB sequence or safe transactional generation. FK `RESTRICT` for academic history. No cascade deleting results. `created_at`, `updated_at` UTC on mutable records; version integer for optimistic updates. `is_active` or explicit domain status and optional `archived_at`, not both contradictory states. Use `DATE` for local effective dates and `TIME` for local recurring slot time; UTC `TIMESTAMPTZ` for events.
- Dates use half-open ranges. For yearly term end display convert `end_exclusive - 1 day`. Score `NUMERIC(12,4)`; policy weights `NUMERIC(7,4)`, coefficient `NUMERIC(10,4)`, published percent `NUMERIC(5,2)`. Confirm precision with school. No binary float for marks. Check nonnegative ranges, required names, valid enum/state transitions. Unique indexes and transactions for invariants; don't rely on client-side JavaScript.
- Only explicitly approved high-risk operations require step-up. No blanket exposure of children to a super-admin dashboard; super admin may administer accounts without reading academic details unless explicitly acting as authorized academic admin under recorded break-glass policy (out of MVP). Two admin roles separated in this proposed design. No silent `super_admin` bypass of object scope.

### 3.2 Core physical table specification
| Table | Primary data and FK | Constraints / behavior |
|---|---|---|
| `users` | id, user_code, normalized login/email (optional), password_hash, role, status, must_change_password, mfa_enabled, encrypted_mfa_secret, auth_version, created_at | unique login/code; single allowed role; no plaintext secrets; role/profile compatibility; last active super admin invariant |
| `auth_sessions` | id, token_digest, user_id, phase (pending_password/pending_mfa/full), issued_at, last_seen_at, expires_at, step_up_at, auth_version, revoked_at | unique token digest; opaque browser cookie token, server state; expiry and active user validated every request; update idle with throttled touches |
| `activation_tokens` | id, user_id, token_digest, purpose, expires_at, used_at | hashed random one-time token or equivalent controlled temporary credential; lock on consumption; revoke old tokens; never log value |
| `student_profiles` | id, student_code, user_id nullable, full_name_kh/en, dob nullable, gender nullable, contact nullable, status | unique student_code, unique nullable user_id; active compatible role; optional login and limited PII |
| `teacher_profiles` | id, teacher_code, user_id nullable, names, contact nullable, status | unique stable teacher_code and nullable account link; no HR/payroll |
| `guardian_profiles` | id, guardian_code, user_id nullable, names, contact nullable, status | unique stable code and nullable account; verification not inferred from phone |
| `guardian_links` | id, student_id, guardian_id, relationship, status, verified_by user, verified_at, revoked_at | one active pair (partial unique); query active + verified + both statuses; retain revoked history |
| `academic_years` | id, code, name, start_date, end_exclusive, is_current, status | unique code; start < end; partial unique current; no overlapping years unless approved |
| `terms` | id, academic_year_id, code, program_type, start_date, end_exclusive, state setup/open/published/locked/archived, grading_policy_id nullable | unique year/code; within year; no overlapping K–12 terms; open->locked transition service; policy belongs to term |
| `grade_levels` | id, code, name_kh/en, level, ordinal, active | unique code; configured grade 1–12 (validate school) |
| `curricula` | id, grade_level_id, stream_code, version, effective_from, active | unique grade/stream/version; preserve old versions; streams configured, not hard-coded grade 10 vs 11 |
| `subjects` | id, code, name_kh/en, active | unique stable code; no global score maximum/coefficient |
| `curriculum_subjects` | id, curriculum_id, subject_id, required | unique curriculum + subject; preserve offered historical versions |
| `classrooms` | id, room_code, capacity, label, active | unique code, positive capacity; effective-dated capacity change if history needed; no changes causing existing invalid slots |
| `class_sections` | id, term_id, curriculum_id, code, homeroom_teacher_id nullable, default_room_id nullable, max_students, status | unique term/code; positive capacity; validate term/curriculum/status; restrict archive when occupied |
| `enrollments` | id, student_id, section_id, start_date, end_exclusive, status, reason, created_by | dates within term; unique overlapping K–12 placement through locked student transaction or exclusion strategy; preserve segments; capacity lock by section |
| `progressions` | id, student_id, source_year_id, decision, reviewed_by, reviewed_at, evidence_ref, destination_enrollment_id nullable, reason | unique student/source_year; explicit decision; destination linked once; review annual approved evidence |
| `teaching_assignments` | id, section_id, curriculum_subject_id, teacher_id, start_date, end_exclusive, status | matching curriculum, dates in term; one primary assignment per section-subject/date; history preserved |
| `timetable_slots` | id, teaching_assignment_id, classroom_id, weekday 0..6 Mon..Sun, start_time, end_time, start_date, end_exclusive, status, nullable unique replaces_slot_id | Implemented 0007: global actual-weekday teacher/room/section conflicts; future linked replacement or ending preserves prefix/attendance; retired only for unused future slots; service and DB serialized writes |
| `calendar_events` | id, term_id, section_id nullable, event_type, title_kh/en, start_date, end_exclusive, cancels_classes, status | term bounds; null section means whole term; cancellation applied at actual occurrence; changes audited |
| `attendance_sessions` | id, timetable_slot_id, local_date, scheduled_end_at, grading_policy_id nullable FK, status draft/submitted/locked/cancelled, version, submitted_at/by | unique slot/date; dated eligibility; Stage 6A requires compatible frozen policy; legacy unknown provenance remains NULL and blocked |
| `attendance_records` | id, session_id, enrollment_id, status unmarked/present/absent/late/excused, remark, version | unique session/enrollment; enrollment covers date; eligible roster completeness required at submit |
| `grading_policies` | id, term_id, version, pass_threshold, thresholds JSONB, rounding_rule, tie_rule, excused_rule, attendance_threshold, state, approved_by, frozen_at | unique term/version; validate ordered boundaries; frozen immutable; term points to current frozen version; all calculations reference it |
| `policy_subjects` | id, policy_id, curriculum_subject_id, coefficient, required | unique policy/curriculum_subject; coefficient >0; assessment total checked before freeze |
| `assessments` | id, policy_subject_id, code, name, kind, assessment_date, max_score, weight | unique policy_subject/code; max>0; weight>0; total 100 per subject; common definitions across class sections within curriculum/term |
| `gradebooks` | id, assignment_id, policy_id, state draft/submitted/returned/approved, version, submitted_by/at, reviewed_by/at, return_reason | unique assignment/policy; enforce matching term and gradebook ownership; historical approval recorded in audit |
| `student_scores` | id, gradebook_id, assessment_id, student_id, enrollment_id, score_state, score nullable, version, recorded_by/at | unique student/assessment (same policy); numeric only for recorded state, 0..max; eligibility on assessment date, same curriculum; version check |
| `result_publications` | Stage 6C: term_id, revision/status, creator_id/auth_version, approved_by/published_at, expires_at, idempotency_key, source_digest, expected_term_version, student_count, context_snapshot, reason, previous_publication_id | Initial revision 1 only; previous NULL; immutable staged proposal; guarded publish with deferred locked term pointer; published row immutable |
| `term_results` | Stage 6C: publication/student/term/grading_policy/cohort_section FKs, average Numeric(5,2), letter_grade, passed, rank/cohort_size, identity_snapshot, attendance_snapshot, remarks | unique publication/student; immutable SELECT/INSERT-only runtime; bounded JSON; issue time on publication |
| `term_result_subjects` | Stage 6C: term_result/curriculum_subject FKs, name_kh/name_en, coefficient Numeric(12,4), average Numeric(24,20), assessment_snapshot | unique result/subject; immutable evidence with canonical full-precision average string; numeric projection is not display authority |
| `correction_requests` | Stage 6A/6B: mutually exclusive attendance target_id or target_score_id FK, term/prior-correction FKs, expected score/record and gradebook/session versions, old/proposed JSONB, reason/state, creator/auth version/reviewer/times/expiry | immutable creator-owned exact-action proposals and applied overlays; originals retained; score amendments require submitted books in open unpublished terms; publication-linked extension remains planned |
| `audit_logs` | id, actor_user_id nullable, action, target_type/id, before_data JSONB, after_data JSONB, reason, request_id, created_at, source_context minimized | insert-only runtime; indexes on created_at/actor/target; allowlist fields; no credentials/PII dumps; not tamper-proof against owner |

Conditional P1 tables: `import_jobs` (implemented 0006: creator/auth version, input/payload digests, immutable bounded expiring JSON, status and non-secret results; authorized server job replaces client-carried token); `leave_requests` (student, applicant, date interval, reason category, state, reviewer); `announcements` and `announcement_targets` (content, target role/term/section, state, author); `notification_reads` unique announcement/user; `short_course_intakes` or approved generalized curriculum model only after design review. Do not overload K–12 grade_level with courses until schema extension reviewed.

### 3.3 Indexes and concurrency
Stage 6C also adds the indexed `terms.current_publication_id` FK. The term pointer and initial publication must commit together; ordinary academic edits remain blocked after publication locks the term. Source/permission rechecks and audit coupling are application transaction responsibilities; database triggers add cohort, lineage and immutability enforcement. The route table below remains a target contract; use the [Stage 6C actual route table](STAGE_6C_REPORTS.md#routes-and-limits) for implemented publication/report endpoints. Full portal and republication designs remain deferred.

Index foreign keys and frequent scoped lookups: enrollment `(student_id,start_date,end_exclusive)`, `(section_id,start_date,end_exclusive)`; assignment `(teacher_id,start_date,end_exclusive)`, `(section_id,curriculum_subject_id)`; timetable `(room_id,weekday)` plus assignment join; attendance `(slot_id,session_date)`, `(enrollment_id)`; scores `(student_id,assessment_id)`, `(gradebook_id)`; result `(term_id,student_id)`, publication current index; audit `(created_at DESC, actor_user_id)`. Query plans measured on synthetic scale, not premature indexes on every column.

Lock existing rows or dedicated resource rows in deterministic order (e.g., student then sorted sections; teacher/room/section resources sorted by type+ID). Re-read checks after lock inside transaction at READ COMMITTED; use database uniqueness/exclusion where straightforward and appropriate retry for serialization/deadlock. Term state checked under lock for all mutations; publication/correction locks term and related source versions. Do not use an in-memory lock across Gunicorn workers. For enrollment overlap, either approved PostgreSQL exclusion range with denormalized program_type guarded by trigger or serialized student row locks; actual integration test mandatory. `audit_service.log()` adds event to existing transaction, never commits internally. Security failures logged separately with rate limits and redaction because business transaction does not commit. No manual edits in DB to bypass application rules.

## 4. Permissions and object policies
Legend: **M** manage within policy/state; **R** read scope; **X** no access; **S** sensitive with step-up/reason. `Self` means derived profile; `Linked` means verified active guardian link; `Assigned` means dated assignment and roster. All roles may manage their own password/language and logout. Admin roles separated; academic admin can request account activation/reset via super admin, not modify roles.

| Resource/action | Super admin | Academic admin | Teacher | Student | Parent |
|---|---|---|---|---|---|
| User account, role, deactivate | M/S | X | X | X | X |
| Account own credentials | M self | M self | M self | M self | M self |
| Audit/security logs | R | X (workflow history only) | X | X | X |
| School years, terms, curriculum, rooms | X | M | R assigned context | R own term | R linked term |
| Student/teacher/guardian profiles | R account metadata only | M | R roster minimum | R self | R linked minimum |
| Verified guardian links | X | M/S revoke or create verified | X | X | R own linked list |
| Enrollment, transfer, progression | X | M | R assigned roster | R self | R linked |
| Teaching assignments/timetable/calendar | X | M | R assigned | R self | R linked |
| Attendance drafts/submit | X | R/monitor | M assigned date & window | X | X |
| Finalized attendance history | X | R | R assigned scope | R self | R linked |
| Locked attendance correction | X | S | X | X | X |
| Policy/assessments | X | M/S freeze | R assigned | R published summary | R published summary linked |
| Gradebook draft / submit | X | R, review | M assigned | X | X |
| Approve/return/publish/lock | X | M/S publish/lock | X | X | X |
| Published result / report download | X | R | R assigned subject only | R self | R linked |
| Grade correction and republish | X | S | X | X | X |
| Dashboard/exports | R own security scope | R academic scope | R assigned | R self | R linked |
| Optional leave request | X | M review | R assigned approved context | M self | M linked |
| Optional announcements | X | M scoped | R recipient | R recipient | R recipient |

### 4.1 Policy contracts
- `require_role(allowed_roles)` checks verified full session + active account. `can_read_student(actor, student_id, resource, date, term)` distinguishes minimum roster, finalized attendance, published result and profile fields. `can_manage_slot(actor, slot_id, date)` resolves assignment, occurrence, active enrollment and window. `can_grade_assessment(actor, gradebook_id, student_id, assessment_id)` checks role, assignment, common definition, eligibility and gradebook status. `can_view_report(actor, publication_id, student_id)` requires published current snapshot (historical revision admin only) and active guardian/student mapping. `can_override(actor, term_id, action)` requires academic admin, recent step-up, correction workflow and explicit reason. Queries should be scoped before fetching collection; check individual object and fields after resolving. Don't implement one broad helper granting all student data to any teacher who taught them.
- Account role changes permitted only when profile compatibility retained; ordinary role changes among admin roles must be stepped-up and audited; converting teacher/student/guardian accounts requires verified school procedure (disable/reprovision). Admin cannot demote/deactivate last active super admin even under race.

## 5. Authentication request sequence
```mermaid
sequenceDiagram
 participant B as Browser
 participant F as Flask guard
 participant S as Session service
 participant P as Policy service
 participant D as PostgreSQL
 B->>F: POST login (CSRF + credentials)
 F->>S: verify password + throttle
 S->>D: create pending session, rotate cookie token
 alt forced password change or MFA required
   S-->>B: restricted next-step route
   B->>F: POST correct next step
   F->>S: validate phase and proof; rotate token
 end
 S-->>B: full session
 B->>F: request protected resource
 F->>S: validate active user, auth_version, idle/absolute timeout
 F->>P: authorize role, object, state and step-up if needed
 alt allowed
   P->>D: scoped query or atomic service write + audit
   D-->>B: authorized response via Flask
 else denied
   F-->>B: 403/404 or login redirect
 end
```

Five gates: (1) HTTPS at trusted proxy, secure cookies, CSRF on unsafe methods; (2) explicit endpoint metadata public/pending/full, authentication phases, active user, server-side idle/absolute timeout; (3) role permission and scoped query; (4) per-object and state authorization; (5) fresh auth for sensitive action + atomic audit. Any failure denies. Public: GET health (minimal), login, required reset token flow and static public assets. Pending session may only use password-change/MFA/setup/verify/logout routes appropriate to phase, not protected pages; avoid redirect loops. No `@public` bypass for MFA proof endpoint. User-agent changes are weak risk telemetry, not conclusive hijack detection; optionally require reauth. Step-up is GET form then POST proof; return to validated same-origin confirmation screen and explicitly resubmit action with CSRF, not replay an unsafe request. Consume challenge, bind to session/user/operation where practical; recheck permissions and version on execution. Prevent open redirect. TOTP secrets encrypted with external key, replay prevention for accepted time step, clock tolerance and rate limit; recovery codes hashed or controlled recovery workflow.

## 6. Use cases
Each use case maps to FR IDs; actor is primary initiator. Detailed alternatives in 03.

| UC | Actor | Trigger / preconditions | Main success flow | Alternatives / outcome | FR |
|---|---|---|---|---|---|
| UC-01 Sign in | All | active account | password → pending phase → replace if needed → MFA if admin → role home | invalid generic error, throttled; expired/pending cannot read data | 01–04,06 |
| UC-02 Account lifecycle | Super admin | full session + step-up | create/reset/deactivate → reason → audit → deliver credential securely | duplicate or last admin protected | 01,05,06 |
| UC-03 Setup term | Academic admin | approved calendar/curriculum | year → term → subjects → rooms → sections → teacher assignments | invalid dates, locked record or missing policy rejected | 07–09,14,23 |
| UC-04 Register/enroll | Academic admin | active student, open section | reuse/new profile → capacity check → enroll → audit | duplicate/capacity rejected, no partial mutation | 10–12 |
| UC-05 Link guardian | Academic admin | verified authorization | select guardian + student → verify → create link | revoke link, access immediately denied | 11 |
| UC-06 Transfer | Academic admin | valid same-curriculum enrollment | close old/create new segment atomically | capacity conflict rolls back; prior records unchanged | 13 |
| UC-07 Progression | Academic admin | final approved annual record | explicit promote/repeat/graduate → next placement if applicable | missing approved evidence prevents progression; no duplicates | 15 |
| UC-08 Schedule | Academic admin | assignment/room/section | date and weekly slot → check conflict → save → view | teacher/room/class conflict shows error; adjacent accepted | 16–18 |
| UC-09 Mark attendance | Teacher | assigned held session/date | roster → marks → save/submit | unmarked blocked at submit; cancellation/future denied | 19–20 |
| UC-10 Correct attendance | Academic admin | locked record and reason | step-up → correction review → audit → revise snapshot if needed | rejected stale version or unauthorized action | 21–22,28 |
| UC-11 Score and submit | Teacher | frozen policy, assigned assessment | enter marks → validation → save → submit | missing/absent/invalid range blocked; return enables revision | 23–25 |
| UC-12 Publish results | Academic admin | approved gradebooks, completeness | compute → preview → approve → snapshot → lock | incomplete record blocks publish; retries idempotent | 26–28 |
| UC-13 Download report | Student/guardian/admin | published result, valid scope | choose term and linked/self student → authorize → render snapshot | missing link or draft denied; no public file | 29,32–33 |
| UC-14 Dashboard | All | full session | query scoped indicators → review details | empty/N/A state, no cross-role leak | 30–35 |
| UC-15 Import (P1) | Academic admin | valid file | upload → preview → commit revalidate atomically | invalid row or stale preview, no partial import | 36 |
| UC-16 Leave/notice (P1) | Guardian/admin | authorized link/scope | submit/review leave or target announcement | no automatic locked overwrite; unauthorized audience denied | 37–38 |
| UC-17 Backup/restore | Operator | restricted credentials, isolated target | encrypted backup → restore → validate → log | failure quarantined; do not overwrite live data | 41 |

## 7. Route contract (proposed server-rendered endpoints)
Use GET only for safe reads/forms, POST for mutations, PRG (Post/Redirect/Get) after success. CSRF token and optimistic version on unsafe forms. Explicit role declaration on every route. `S` = step-up. IDs are server-resolved; no client-supplied user_id or role trusted.

| Method / path | Role / scope | Purpose / rejection |
|---|---|---|
| GET `/health` | public | minimal readiness response; no versions or config |
| GET/POST `/auth/login` | public | credential + throttle; no next URL unless validated |
| GET/POST `/auth/change-password` | proper pending/full self | forced or normal change; revoke old sessions |
| GET/POST `/auth/mfa/setup`, `/auth/mfa/verify` | pending MFA | enroll/verify; deny unrelated phase |
| GET/POST `/auth/step-up` | full | fresh proof, then explicit confirmation |
| POST `/auth/logout` | pending/full self | revoke current session, clear cookie |
| GET `/dashboard` | full | redirect to scoped role landing |
| GET/POST `/super/users`, `/super/users/new` | super admin | list/provision; unique validation |
| POST `/super/users/<id>/disable`, `/reset`, `/role` | super admin S | last admin, revoke sessions, reason |
| GET `/super/audit` | super admin | filtered redacted paginated view |
| GET/POST `/academic/years`, `/terms`, `/curricula`, `/subjects`, `/rooms`, `/sections` | academic admin | setup; lock and state checks; distinct create/edit POST endpoints |
| GET/POST `/academic/students`, `/teachers`, `/guardians`, `/guardian-links` | academic admin | profile/verification; step-up for link grant/revoke |
| POST `/academic/enrollments`, `/<id>/transfer`, `/<id>/withdraw` | academic admin | eligibility/capacity/audit; term lock |
| POST `/academic/progressions` | academic admin | annual decision; idempotent |
| GET/POST `/academic/assignments`, `/calendar`, `/timetable` | academic admin | scope, date/interval checks |
| GET `/teacher/schedule` | teacher assigned | current weekly + dated occurrences |
| GET/POST `/teacher/attendance/<slot_id>?date=YYYY-MM-DD` | teacher assigned | dated roster, draft, submit distinct action; invalid date denied |
| POST `/academic/attendance/<id>/corrections` | academic admin S | staged correction; mandatory reason |
| GET/POST `/academic/terms/<id>/policies`, `/assessments` | academic admin | freeze with step-up; no mutable published policy |
| GET/POST `/teacher/gradebooks/<id>`; POST `/submit` | teacher assigned | score validation; optimistic version |
| POST `/academic/gradebooks/<id>/review` | academic admin | approve or return; reason/version |
| GET `/academic/terms/<id>/results/preview` | academic admin | completeness and calculated preview, no public result |
| POST `/academic/terms/<id>/publish`, `/lock` | academic admin S | atomic snapshot; reject incomplete data |
| POST `/academic/terms/<id>/corrections` | academic admin S | stage and apply reviewed revision |
| GET `/academic/results/<student_id>/<term_id>/pdf` | academic admin | snapshot authorized; export audit |
| GET `/portal/overview`, `/schedule`, `/attendance`, `/results` | student self / parent linked | child id only parent, validated every request |
| GET `/portal/results/<term_id>/pdf` | student self / parent linked | current published snapshot only; no-store |
| GET/POST `/academic/import`, POST `/commit` | academic admin P1 | preview token, revalidation, bounds |

Routes not declared are denied by guard (unknown routes may return generic 404). Error responses 400 invalid input, 401/login for unauthenticated, 403 unauthorized, 404 not found/non-disclosing, 409 stale version/conflict, 422 domain validation where suitable. HTML forms display field errors; log correlation IDs, no stack traces in production. Data export authorization must occur before generation.

## 8. Deployment/security boundary
HTTPS only remote environment, secure trusted proxy configuration (exact trusted hop count), non-root Gunicorn, no public database port; proxy on public network and web private DB network. Secrets passed via deployment secret manager or protected mounted files, never image/Git. Run migrations as owner in separate one-shot service; runtime limited SELECT/INSERT/UPDATE on appropriate tables, no broad DELETE on history or audit, no DDL/TRUNCATE; audit insert/select limited to need. Future external append-only log/monitoring is optional; DB owner can alter local audit, so don't label tamper-proof. Backup role read privileges only as required; encrypted files off-host, verified restore. Security headers, rate limits, upload bounds, error monitoring, dependency scanning, no unreviewed external network from report renderer. Demo uses synthetic records only. Live use requires additional independent security/privacy review and school authorization.
