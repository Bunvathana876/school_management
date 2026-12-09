# School Management System — Architecture

**Version:** 1.11 proposed architecture with Stage 1–6C implementation notes · **Date:** 05 December 2026 (Asia/Phnom_Penh)  
**Implementation status:** Stage 1 foundation/roles and Stage 2 models, migration and demo seed are implemented. See [Stage 1](docs/STAGE_1_FOUNDATION.md) and [Stage 2 setup, schema mapping and evidence](docs/STAGE_2_MODELS.md). Stage 3A implements server-session validation, guard/decorators, scoped ABAC and request audit; see [security evidence](docs/STAGE_3A_SECURITY.md). Stage 3B adds credential verification, session issuance, authentication/MFA forms and five account landing pages; see [authentication evidence](docs/STAGE_3B_AUTHENTICATION.md). Stage 4 adds the super-admin identity/security workspace, controlled password reset and redacted audit viewer; see [administration evidence](docs/STAGE_4_SUPER_ADMIN.md). Stage 5A adds academic setup, K–12 enrollment/transfers and verified guardian authority; see [setup evidence](docs/STAGE_5A_ACADEMIC_SETUP.md). Stage 5B adds bounded CSV onboarding into independent profiles, K–12 enrollment and pending guardian links, with creator-bound preview jobs and non-secret summaries; see [CSV evidence](docs/STAGE_5B_CSV_IMPORT.md). Stage 5C adds academic-admin timetable validation, future revisions, weekly class/teacher views and audited print/CSV; see [timetable evidence](docs/STAGE_5C_TIMETABLE.md). Stage 6A adds the teacher week/mobile attendance, policy-bound drafts/submission/deadline checks, academic-admin staged amendments and scoped finalized rates; see [attendance evidence](docs/STAGE_6A_ATTENDANCE.md). Stage 6B adds versioned demonstration policy setup/freezing, common assessments, teacher gradebooks, academic review, immutable submitted-score amendments and Decimal calculation previews; see [grading evidence](docs/STAGE_6B_GRADING.md). Stage 6C adds initial whole-term publication with fresh confirmation, immutable snapshots, term locking and private K–12 individual/class ZIP reports, with scoped student/guardian report lists; see [publication/report evidence](docs/STAGE_6C_REPORTS.md). Reports remain Sample / Demonstration; the short-course template has no live certificate endpoint. Calendar management, school-policy approval workflow, lost-authenticator recovery, published correction revisions and deployment remain unimplemented. School-policy approvals are unchanged.

## 1. Authority, status and decisions

This is the single entry point for the project's architecture: domain boundaries, technology target, security pipeline, permission matrix, data relationships, transaction contracts, deployment and verification. It consolidates the requested architecture with the V2 repository. It does not convert an unapproved school rule into policy or describe planned capabilities as implemented.

The request to make this the sole project source of truth conflicts with the repository's explicit division of authority. **Proposed resolution:** use this file as the consolidated architecture contract; retain the documents below as the authoritative requirement IDs, business rules, approval evidence and sequencing. Ratification and any corresponding changes to those documents belong to the review gate. Until then, differences explicitly listed here are proposals, and dependent implementation must not choose a conflicting interpretation silently.

| Source | Authority retained |
|---|---|
| [Repository instructions](AGENTS.md), [README](README.md) | Implementation contract, actual starter scope, proposed baseline status |
| [SRS](docs/02_SRS.md) | FR-01–FR-42, NFR-01–NFR-15 and acceptance criteria |
| [Business processes](docs/03_BUSINESS_PROCESSES.md) | Dated eligibility, workflows, formulas and policy approval boundaries |
| [System design](docs/04_SYSTEM_DESIGN.md) | Existing proposed architecture and data contracts; reconcile changes here before schema implementation |
| [UI/UX](docs/05_UI_UX.md) | Role screens, bilingual and mobile acceptance |
| [Backlog](docs/06_PRODUCT_BACKLOG.md), [sprints](docs/07_SPRINT_PLAN.md), [build playbook](docs/08_AI_AGENT_BUILD_PLAYBOOK_V2.md) | P0/P1 ordering, one increment at a time, G0–G7 gates |
| [Development/testing](docs/09_DEVELOPMENT_TESTING.md), [traceability](docs/requirements_traceability.json) | Required tests and recorded implementation status |
| [Research plan](docs/10_THESIS_RESEARCH.md), [decision register](docs/11_DECISIONS_REFERENCES.md) | Approval owners, research ethics, unresolved D-01–D-15 and references |

`reference/original_playbook.txt` is historical. The architecture, Stage 1 and Stage 2 requests authorize their respective increments, not school-policy or production-readiness approval. The factory exposes `/health` and packaged static assets with default-deny access, initialized extensions and validated configuration; the starter domain functions remain in `app/services/rules.py`. Role SQL, actual privilege tests, domain persistence and the authentication slice now exist. Complete academic workflows, official report approval and deployment remain pending; Stage 6C implements the explicitly authorized sample-report slice. [STARTER_TEST_RESULTS.md](STARTER_TEST_RESULTS.md) records prior starter evidence; current foundation evidence is in the Stage 1 report.

### 1.1 Discrepancies and proposed resolutions

All entries below remain **pending review**. None changes permissions, scope priority or database schema in this increment.

| Topic | Requested target versus V2 baseline | Proposed resolution / blocking decision |
|---|---|---|
| Project authority | One architecture file versus distributed traceable specifications | Consolidate architecture here, preserve the source responsibilities above; ratify at G0 |
| Production readiness | Production-ready system versus secure thesis demonstration | Design for the requested production topology; claim readiness only after evidence and separate live-use authorization. D-01, D-11–D-13 |
| Two curriculum tracks | K–12 and short courses upfront versus conditional FR-40 | Describe both tracks; keep short-course implementation conditional on D-01/D-14 and a separate schema review |
| Academic policy | Grades 1–12, streams 10–12, monthly/semester exams and named “MoEYS” A–F scale versus unverified school rules | Preserve these as requested configuration examples. Validate structure, stream start, assessments and scales under D-03/D-05; do not label them official |
| Framework/database | Required Flask-Login and PostgreSQL 18+ versus optional helper and compatible supported PostgreSQL | Adopt these as requested target choices; select and test exact pins under D-11. No floating latest-version installation |
| Gate numbering | Requested Gate 4 step-up / Gate 5 ABAC+audit versus doc 04 Gate 4 objects / Gate 5 step-up+audit | Use the requested numbering here; preliminary object scoping must still precede a step-up challenge, and final object/state checks occur in the write transaction |
| Session binding | User-Agent binding described as hijack detection versus weak risk signal | Compare a minimized User-Agent fingerprint and require reauthentication on mismatch as a proposed strict setting; it cannot prove identity or stop an attacker copying the header. D-12 |
| Administrator powers | Requested super-admin blueprint owns global academic rules versus V2 academic-admin ownership | Preserve V2 separation pending D-08: super admin manages identity/security and redacted audit; academic admin freezes academic policies and corrects records |
| Entity names | `User`, `ParentStudent`, `GradeProgram` and a small operational schema versus independent profiles, curriculum versions, sessions and snapshots | Keep the richer V2 contracts. Map `ParentStudent` to `GuardianLink` and `GradeProgram` to grade/curriculum entities; never merge school profiles into login accounts |
| Removal fields | `is_active=False` and `deleted_at` versus domain status/archiving | Use soft deactivation for users/reference profiles; retain dated statuses for academic history. A deletion marker must not exclude historical eligibility or mutate a published snapshot. D-07/D-15 |
| Settings | Global grading/attendance settings versus frozen term policy | `SchoolSetting` holds allowlisted presentation/operational values; academic rules live in versioned policy snapshots. D-04/D-05/D-08 |
| File names | Requested service/blueprint tree versus doc 04 illustrative names | Use the expanded target tree in section 4; it is a naming proposal, not a rename or creation of those files |

### 1.2 Stage 2 implementation clarification

On 03 December 2026 the user explicitly chose **“Follow ARCHITECTURE.md models (recommended)”** over the simplified Stage 2 field list. The architecture names and separation below govern that increment. [Stage 2](docs/STAGE_2_MODELS.md) records exact field mappings, the 26 implemented tables, deferred tables and tests. This is technical schema authorization, not approval of D-03–05 or other school rules.

The initial migration uses a conservative transaction advisory lock before domain statements and READ COMMITTED rechecks. This precedes all row locks and protects concurrent foundation writes; replacing it with the finer scoped strategy in §7.6 is future reviewed work. MFA ciphertext fields are reserved but constrained NULL until encryption is implemented. Publication pointers arrive with publication tables. Curriculum/policy/catalog business versions have explicit names separate from optimistic row `version`. SchoolSetting uses its unique `key` as primary key. The explicitly requested short-course samples create only a catalog, not the optional course workflow. Seed stream examples start at grade 11, as requested; D-03 remains open.

### 1.3 Stage 3A implementation clarification

The user explicitly chose **“Keep the architecture: super admin manages identity/security only (recommended)”** when Stage 3A's broad student-read list conflicted with §6. No academic super-admin bypass is added. [Stage 3A](docs/STAGE_3A_SECURITY.md) records the implementation and API mappings: mutation audit joins its service transaction; denied events use a bounded separate transaction; MFA is phase restricted; server sessions replace cookie flags; step-up binds an action/method/object and safe confirmation; incomplete teacher mutation context denies access.

Revision `0002` adds AuthSession and audit lookup/identity-version support. The initial eight-hour authentication deadline survives token rotation. Session invalidation/challenge changes and their bounded audit events are atomic. No credential verifier, issuance route, MFA encryption or academic route is enabled. The public allowlist retains minimal health/static alongside future login/reset entry; no unrestricted MFA route exists. D-08/D-12's broader school/operations decisions remain pending.

### 1.4 Outstanding approvals

| Decision | Required evidence / owner | Blocks |
|---|---|---|
| D-01 | School/campus, thesis scope and short-course priority; supervisor/student | G0 scope |
| D-02 | Team, available hours, university format and deadline; supervisor/student | Schedule commitment |
| D-03 | School curriculum, grades, streams, subjects and calendar; academic admin | Academic setup |
| D-04 | Attendance statuses, denominator, edit window and corrections; academic admin | Attendance policy |
| D-05 | Annotated grading, rounding, missing-score, ranking and annual progression examples; academic admin/sponsor | Policy freeze and official results |
| D-06 | Anonymized report specimen, Khmer labels and issue/signature rules; academic admin | Official report layout |
| D-07 | Guardian verification, minimum fields, retention and ethics; school/supervisor | Personal data access and evaluation |
| D-08 | Admin separation, approval powers and correction reviewers; school/IT | Permission baseline and sensitive workflows |
| D-09 | Half-open placement, transfer rules and cohort date; academic admin | Enrollment and publication |
| D-10 | Time zone, operating hours, capacity and overlapping intakes; academic admin | Scheduling |
| D-11 | Tested Python/PostgreSQL/dependency pins and hosting; student/IT | Reproducible foundation |
| D-12 | Session limits, MFA/recovery, key custody, audit access, backup targets; IT/sponsor | Security and operations |
| D-13 | Authorized participants, synthetic dataset and evaluation targets; school/supervisor | UAT and research claims |
| D-14 | P1 capacity and short-course schema/policy; supervisor/student | Optional modules |
| D-15 | Snapshot contents, correction atomicity and retention; academic admin/IT | Publication and historical integrity |

Approval format remains `decision ID | approved/rejected/revised | decision and reason | owner/date | affected requirements | evidence link`. The explicit technical and permission decisions for Stages 2–4 are recorded in their implementation notes; no school/supervisor policy approval is inferred.

### Stage 3B implementation mapping — 03 December 2026

The user approved a pinned `cryptography` dependency with an external key file and use of the existing account login identifier for email, retaining 15–256-character passwords and server-side phases. [Stage 3B](docs/STAGE_3B_AUTHENTICATION.md) records exact routes, limits, setup, tests and remaining review gates. The requested routes use `/login`, `/change-password`, `/mfa/setup`, `/mfa/verify`, `/step-up`, `/logout` and `/dashboard` without an `/auth` URL prefix; Blueprint endpoint names remain `auth.*` for guard compatibility. Full authenticated users may also change their own password. MFA enrollment starts with a CSRF-protected POST, while GET displays existing pending setup. Dashboard destinations are role-specific account landing pages without academic data.

Revision `0003` adds `AuthThrottle` in `app/models/user.py` (`auth_throttles`: HMAC bucket primary key, UTC window start, bounded attempt counter), and encrypted pending enrollment/key-version/expiry fields to AuthSession. It enables complete encrypted MFA state, prevents backward TOTP steps and ambiguous login namespaces, and retains historical grants/rotation contracts. Fernet secrets bind their purpose, account and (for pending enrollment) session. Keys stay in an external private versioned file; missing production key configuration fails startup. Credentials/attempts/session transitions and audit are atomic. Recovery, operational key migration/restore, production topology and full G1 remain review work.

### Stage 4 implementation mapping — 03 December 2026

[Stage 4 evidence](docs/STAGE_4_SUPER_ADMIN.md) records the identity/security workspace at `/admin/super`, superseding the earlier `/super-admin/dashboard` destination. Every route requires the super-admin role. The earlier explicit identity-only permission decision still excludes academic thresholds and term locking; `/admin/super/settings` denies access. Names are a limited read-only projection from profiles already linked to accounts. No school-profile or academic mutation is enabled.

Revision `0004` adds `ActivationToken` and `AdminAction` in `app/models/user.py`. Temporary activation/reset passwords expire after 24 hours, are consumed once during login, and are shown only in a no-store success POST. Immutable ten-minute actor-owned proposals bind sensitive changes to a fresh five-minute step-up proof and explicit confirmation POST. The confirmation-only decorator opt-in does not broaden generic GET proof to other POST routes. Live security versions, object/state rules and last-admin protection are rechecked in the atomic domain/audit transaction. Deactivation is soft; resets retain MFA and revoke sessions. The audit viewer applies additional read-time redaction and never exposes academic payloads. No dependencies or prior migrations changed; full G1 and school-policy approval remain pending.

### Stage 5A implementation mapping — 03 December 2026

The user explicitly selected **“K–12 plus course calendars; defer course enrollment (Recommended)”** for the §7.7 schema review question. Existing architecture/profile and identity-only super-admin decisions still apply. [Stage 5A evidence](docs/STAGE_5A_ACADEMIC_SETUP.md) records the academic-admin-only workspace at `/admin/academic`, replacing `/academic/dashboard`. GradeLevel/Curriculum/CurriculumSubject remain distinct; no global subject coefficients/maxima are added. Short-course Terms are calendars only, with no course enrollment extension.

Revision `0005` adds bilingual ClassSection display names, backfills existing codes without changing historical row versions/timestamps, and adds setup integrity guards. CRUD follows existing immutable identity/calendar/version contracts and soft archival, with no locked-term override. Minimal independent profile registration supports the requested enrollment/guardian workflow. Enrollment counts all overlapping dated segments against class/room limits; transfer closes/creates atomically within the same term/curriculum and preserves score/attendance references. Guardian grants/revocations use exact link/version/operation-bound step-up and explicit confirmation, with live state rechecks and atomic audit. No full profile-editing, withdrawal/progression, teaching-assignment, grading-policy, publication or course-intake workflow is added. School approvals and complete G2 remain pending.

## 2. Project identity and domain boundaries

The target is a school management system for **one private school in Cambodia, one campus**, with five application roles: `super_admin`, `academic_admin`, `teacher`, `student`, `parent`. Parent access means a verified authorized guardian relationship. A person can have a school profile without a login; an account has one role in the MVP. The database/backup operator is an infrastructure identity, not a sixth application role.

### 2.1 Curriculum tracks

| Track | Requested capabilities | Policy boundary |
|---|---|---|
| Khmer General Knowledge Program | Grades 1–6 primary, 7–9 lower secondary, 10–12 upper secondary; configurable Science and Social Science streams; monthly assessments, Semester 1 and Semester 2 exams; subject coefficients and class ranking | Requested 6-3-3 model. Actual stream start, offerings, exam frequency, annual weighting and promotion require D-03/D-05. No hardcoded assumption about grade 10 versus 11 stream start |
| Short courses | English, Chinese and Computer examples; modular subjects, flexible intake dates, percentage or pass/fail results | FR-40/P1. Separate policy and intake model; no K–12 ranking or promotion rules inherited. Concurrent enrollment and certificates require D-14 |

The requested letter-scale example is A: 90–100, B: 80–89, C: 70–79, D: 60–69, E: 50–59, F: below 50. For decimal percentages, its proposed interpretation is `[90,100]`, `[80,90)`, `[70,80)`, `[60,70)`, `[50,60)`, `[0,50)`, respectively; values outside 0–100 are invalid. D-05 must approve both the thresholds and whether classification uses rounded values. This is a demonstration policy, **not a verified official MoEYS scale**.

### 2.2 Included and excluded work

P0 comprises identity/security, profiles/guardian authority, K–12 structure, dated enrollment and progression, teaching assignments, calendar/timetable, attendance, grading/review/publication/correction, individual reports, role dashboards, read-only family portals, scoped exports, bilingual/mobile UX, audit and recovery.

P1 comprises CSV onboarding (FR-36), leave (FR-37), announcements (FR-38), class PDF batches (FR-39) and short courses (FR-40). Their architecture may be described here; implementation requires the existing scope/capacity gates. Finance, tuition billing and payment gateways are strictly excluded and reserved for a separately approved Phase 2. There are no finance tables, endpoints, payment SDKs or financial fields in this design. Payroll, LMS, library, transport, biometrics, chat/messaging, multi-campus tenancy, native apps and government integrations also remain excluded.

### 2.3 Language, numbers and time

Use UTF-8 through HTTP, Python, PostgreSQL, templates, CSV and PDF. Serve locally packaged, licensed `Noto Sans Khmer` regular/bold fonts; review Khmer shaping, subscripts, vowels and line wrapping with a Khmer reader. English and Khmer names are independent fields, not machine-derived transliterations. CSV imports accept UTF-8 with or without BOM using `utf-8-sig`; spreadsheet-oriented exports use a UTF-8 BOM and formula-safe cells.

Use Python `Decimal` from decimal strings and PostgreSQL `NUMERIC`, with an explicit versioned rounding rule. Use timezone-aware UTC timestamps (`TIMESTAMPTZ`) for events and `Asia/Phnom_Penh` business dates. Effective date intervals and lesson times are half-open `[start, end)`. UI inclusive last dates convert once at the boundary; a one-day interval ends on the following date. Local recurring times use `TIME`, occurrence dates use `DATE`; derive the occurrence instant with the school time zone.

## 3. Architecture and production topology

Use a modular Flask monolith: server-rendered Jinja templates and modest progressive JavaScript, services owning business transactions, SQLAlchemy persistence and one PostgreSQL database. The scope does not justify microservices, a SPA, Redis or a background queue. New major dependencies require approval.

```mermaid
flowchart LR
    Browser[Five role browser clients] -->|HTTPS 443| Nginx[Nginx TLS and security headers]
    subgraph Host[Deployment host]
        Nginx -->|Private upstream| Gunicorn[Gunicorn non-root container]
        Gunicorn --> Flask[Flask application factory and Blueprints]
        Flask --> Security[Request guards and object policies]
        Security --> Services[Domain services and transactions]
        Services -->|Restricted runtime identity| DB[(PostgreSQL private internal network)]
        Services --> PDF[Bounded WeasyPrint renderer and local fonts]
        Migration[Separate migration job] -->|sms_owner only| DB
        Backup[Restricted backup operator] -->|Read required data| DB
    end
    Backup --> Storage[Encrypted off-host backup storage]
```

Only Nginx is publicly reachable. Port 80, if enabled, redirects to HTTPS; no application data is served over it. Gunicorn and PostgreSQL have no public host port. PostgreSQL port `5432` remains on the private Docker network; Nginx has no need to join the database network. Trust forwarded headers only from the configured proxy and exact hop count. Network position never grants an application permission.

### 3.1 Target stack and pinning contract

| Component | Target | Responsibility / verification |
|---|---|---|
| Python | 3.12+; one tested exact runtime/image | Decimal, `zoneinfo`, typed services; validate the chosen runtime under D-11 |
| Flask | Factory + Blueprints | Register extensions, explicit route metadata, guards, error handlers; production debug off |
| SQLAlchemy / driver | SQLAlchemy 2.x ORM, psycopg2-binary (explicit Stage 1 user choice) | Parameterized data access, explicit service transactions, PostgreSQL integration tests; supersedes the proposed psycopg 3 driver |
| Migrations | Flask-Migrate / Alembic | Reviewed schema/privilege revisions, separate migration credentials |
| Identity | Flask-Login + explicit server-side sessions | Identity helper only; revocation, MFA phases, role checks and step-up remain project responsibilities |
| Request safety | Flask-WTF | CSRF for all unsafe browser requests, server form validation |
| MFA/password | PyOTP, vetted memory-hard password hashing | Encrypt TOTP secrets using a reviewed library and external key; select/pin the encryption dependency at G1, no custom cryptography |
| UI/localization | Jinja2, Bootstrap 5, Flask-Babel, local Noto Sans Khmer | Escaping, bilingual labels, accessible responsive forms |
| PDF | WeasyPrint with tested native text/font dependencies | Local resource allowlist, complex-script shaping, bounds and snapshot-only inputs |
| Database | PostgreSQL 18+ requested target | Choose a supported exact release at G1; JSONB audit, constraints, row locks, distinct roles |
| Serving | Nginx → Gunicorn; Docker Compose | HTTPS, non-root runtime, private database, bounded resources |
| Verification | Pytest + real PostgreSQL; browser checks when applicable | Role/object negatives, concurrency, migrations, localization and recovery |

`requirements.txt` now pins all 39 installed direct/transitive packages for the tested Stage 1 Python 3.12.12 environment, including the requested psycopg2-binary, PyOTP, qrcode, Pillow and WeasyPrint. Actual database checks use PostgreSQL 18.7. The exact evidence and future-feature import-only limitations are recorded in the Stage 1 report. Target Linux/container/native-package compatibility and full feature verification remain G1/G7 work. “3.12+” and “18+” are target constraints, not proof of every later version's compatibility.

WeasyPrint installation depends on native rendering libraries as well as Python packages; the target container needs a tested font/rendering stack. See [WeasyPrint installation documentation](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#installation). This reference does not select or approve a package version.

### 3.2 Layer contracts

| Layer | Owns | Must not do |
|---|---|---|
| Factory/config/extensions | Configuration validation, extension initialization, route registration and guard setup | Connect as migration owner in normal runtime; expose academic routes before security gates |
| Blueprints/forms/templates | HTTP parsing, validated form DTOs, invoking services, response/PRG and escaped display | Calculate grades, determine capacity, trust submitted actor/role, independently commit domain data |
| Security | Session phase, route role, step-up freshness, query/object/field/state policies | Grant access merely because a navigation item is visible or an ID is difficult to guess |
| Services | Business rules, lock order, validation under locks, mutation and audit transaction | Commit from an audit helper; bypass object policy for a CLI/import/export path |
| Models/database | Keys, types, constraints, immutable record protections and version columns | Replace semantic authorization with a foreign key alone |
| Pure domain rules | Deterministic date/score/attendance calculations | Read HTTP sessions, commit SQL or assume school policy is official |
| Reporting/import | Bounded conversion of authorized data | Fetch arbitrary URLs/files, export credentials, trust a stale preview |

## 4. Complete target directory blueprint

The root below is the current repository; it is not a request to create a nested `school_management_system` directory. Files shown are **planned unless already present**. Stage 1 creates every listed directory and Python package marker, plus the specifically requested foundation files; model/service/deployment placeholders do not imply implemented features. The tree expands the requested layout to retain V2 identity, historical and publication models.

```text
SMS_Thesis_V2/
├── ARCHITECTURE.md
├── AGENTS.md
├── README.md
├── STARTER_TEST_RESULTS.md
├── BUILD_PROMPTS.md                 # future index to docs/08; never a competing playbook
├── run.py
├── requirements.txt                # Stage 1 exact tested direct/transitive pins
├── .env.example                    # variable names/placeholders only, no secrets
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── nginx/
│   └── default.conf
├── scripts/
│   ├── init_db_roles.sql
│   ├── apply_runtime_grants.sql      # Stage 1 atomic reviewed post-migration grants
│   ├── backup_db.sh
│   └── restore_db.sh
├── app/
│   ├── __init__.py                  # create_app(); existing minimal factory
│   ├── config.py                    # Development, Testing, Production configs
│   ├── extensions.py                # db, migrate, login_manager, csrf, babel
│   ├── cli.py                       # safe provisioning and synthetic fixtures
│   ├── models/
│   │   ├── __init__.py
│   │   ├── base.py                  # shared IDs, versions, exact numerics and UTC types
│   │   ├── user.py                  # User, AuthSession, AuthThrottle, ActivationToken, AdminAction
│   │   ├── profiles.py              # StudentProfile, TeacherProfile, GuardianProfile, GuardianLink
│   │   ├── academic.py              # AcademicYear, Term, GradeLevel, Curriculum,
│   │   │                           # Subject, CurriculumSubject, Classroom, SchoolSetting
│   │   ├── enrollment.py            # ClassSection, Enrollment, TeachingAssignment, Progression
│   │   ├── scheduling.py            # TimetableSlot, CalendarEvent
│   │   ├── operations.py            # AttendanceSession, AttendanceRecord, Assessment,
│   │   │                           # Gradebook, StudentScore
│   │   ├── grading.py               # GradingPolicy, PolicySubject
│   │   ├── publication.py           # ResultPublication, TermResult, TermResultSubject,
│   │   │                           # CorrectionRequest
│   │   ├── imports.py               # Stage 5B ImportJob; immutable, expiring preview
│   │   ├── audit.py                 # AuditLog
│   │   └── short_courses.py         # P1 only after separate schema approval
│   ├── security/
│   │   ├── __init__.py
│   │   ├── decorators.py            # @public, @role_required, @step_up_required
│   │   ├── session_guard.py         # global before_request, explicit auth phases
│   │   ├── sessions.py              # opaque token lifecycle and revocation
│   │   ├── step_up.py               # proof freshness and action confirmation
│   │   └── policies.py              # role/object/field/state authorization
│   ├── services/
│   │   ├── __init__.py
│   │   ├── rules.py                 # existing pure domain kernel
│   │   ├── identity_service.py      # accounts, activation, MFA, recovery
│   │   ├── academic_service.py      # structure, profiles, verified guardian links
│   │   ├── enrollment_service.py    # capacity, transfers, assignments, progression
│   │   ├── audit_service.py         # log_audit(), adds to caller transaction
│   │   ├── seed_service.py          # atomic local demo bootstrap
│   │   ├── schedule_service.py      # dated recurrence and resource conflicts
│   │   ├── attendance_service.py    # roster, submit, lock and correction
│   │   ├── grading_service.py       # policy, gradebook, Decimal calculations
│   │   ├── publication_service.py   # Stage 6C initial snapshots; revisions deferred
│   │   ├── import_service.py        # P1 UTF-8-sig preview/revalidation
│   │   ├── pdf_service.py           # authorized snapshot, Khmer/English rendering
│   │   └── pdf_worker.py            # isolated bounded local-font renderer
│   ├── blueprints/
│   │   ├── __init__.py
│   │   ├── auth.py                  # login, password, MFA, step-up, reset, logout
│   │   ├── admin_super.py           # identity/security settings and redacted audit
│   │   ├── admin_academic.py        # structure, policies, review/corrections, reports
│   │   ├── teacher.py               # assigned schedule, attendance, gradebook
│   │   └── portal.py                # self/verified-child read-only views
│   ├── forms/                      # server-side form and action validation
│   ├── translations/               # reviewed Khmer and English catalogs
│   ├── static/
│   │   ├── css/
│   │   ├── js/
│   │   └── fonts/                  # NotoSansKhmer-Regular.ttf, -Bold.ttf, license
│   └── templates/
│       ├── base.html
│       ├── errors/                 # 400, 403, 404, 409, 500
│       ├── auth/
│       ├── admin_super/
│       ├── admin_academic/
│       ├── teacher/
│       ├── portal/
│       └── pdf/                    # report_card_k12.html, report_card_short.html (P1)
├── migrations/
├── tests/
│   ├── conftest.py
│   ├── test_app.py                 # existing factory tests
│   ├── test_foundation.py           # Stage 1 config, CSRF and fail-closed requests
│   ├── test_rules.py               # existing domain tests
│   ├── test_auth_zerotrust.py
│   ├── test_idor_policies.py
│   ├── test_schedule_conflicts.py
│   ├── test_grading.py
│   ├── test_enrollment_concurrency.py
│   ├── test_attendance_history.py
│   ├── test_audit_transactions.py
│   ├── test_publication_revisions.py
│   ├── test_postgresql_privileges.py
│   ├── test_migrations.py
│   ├── test_reports_localization.py
│   └── e2e/
├── docs/                           # existing numbered specifications and evidence
├── wireframes/                     # illustrative synthetic prototype
└── reference/                      # historical material
```

`GuardianLink` is the requested `ParentStudent` relationship with verified authority and independent profiles. `GradeLevel` + `Curriculum` + `CurriculumSubject` replace the ambiguous `GradeProgram` aggregate. `TimetableSlot` is in scheduling rather than enrollment; its authorization still derives from the teaching assignment. The user selected these names for Stage 2; doc 04 records the reconciliation. They do not create duplicate tables or parallel implementations. Optional leave/announcement/import models are added only with their own approved P1 increment.

## 5. Five-gate request security architecture

This is a **Zero Trust-inspired application architecture**. NIST SP 800-207 describes resource-focused controls without implicit trust from network location; it does not prescribe this project's five decorators or certify the application. [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final)

### 5.1 Gates and failure behavior

| Gate | Contract | Failure |
|---|---|---|
| 1 — Transport & CSRF | Production HTTPS; `Secure`, `HttpOnly`, `SameSite=Strict` session cookies; narrow host/path scope; CSRF on POST/PUT/PATCH/DELETE including login, logout, MFA and reset; request/form limits | Reject unsafe requests without a valid token; do not process credentials over HTTP or replay unsafe redirects |
| 2 — Deny-by-default session guard | Global `before_request`; explicit public/pending/full endpoint metadata; active account, token digest, session phase, auth version, password-change flag, admin MFA, idle/absolute expiry and User-Agent comparison | No academic data before full auth; expired/revoked session becomes invalid; redirect to correct auth phase for safe HTML navigation, otherwise explicit denial |
| 3 — RBAC route guard | `@role_required(...)` on protected routes; role from database, never request; coarse scope resolved before challenge | Wrong role or undeclared permission denied; super admin has no implicit academic bypass |
| 4 — Step-up authentication | `@step_up_required(max_age=300)` on declared sensitive actions; recent password and required administrator MFA; proof bound to server session and intended action | Present proof/confirmation flow; never queue and automatically replay the original mutation |
| 5 — ABAC object authorization & audit | Scope queries, check every object/field/date/state, revalidate under write locks; `log_audit()` joins domain transaction; downloads authorize before rendering and log access | Deny IDOR or invalid state; roll back domain changes if audit fails; no unauthorized PDF bytes or partial publication |

All requests pass through applicable checks. A public health/static/login endpoint has an explicit public classification; it does not need an authenticated role or step-up. Public static means packaged CSS/JS/fonts only: no uploaded files, student media or reports in `static/`. MFA enrollment/verification is phase-restricted, never public. A route without declared access metadata fails closed. Unknown URLs may return a generic 404.

Secure cookie flags are defense in depth; CSRF remains a separate token control. Escape untrusted template content, restrict CSP and validate host headers; exact header values require deployment tests. [Flask security guidance](https://flask.palletsprojects.com/en/stable/web-security/)

```mermaid
flowchart TD
    R[Incoming HTTP request] --> G1[Gate 1: HTTPS, bounds and CSRF]
    G1 --> G2[Gate 2: endpoint metadata and session phase]
    G2 --> P{Explicit public route?}
    P -->|Yes| Public[Minimal public handler]
    P -->|No| G3[Gate 3: role and preliminary scope]
    G3 --> G4{Gate 4: sensitive action with fresh proof?}
    G4 -->|Proof missing| Proof[Restricted step-up form]
    Proof --> Confirm[Safe action confirmation; new explicit submit]
    Confirm --> R
    G4 -->|Not required or valid| G5[Gate 5: scoped objects, fields and state]
    G5 --> Service[Service transaction or authorized read]
    Service --> Audit[Atomic mutation audit or download access event]
    Audit --> Response[Scoped response with safe headers]
    G1 -. Failure .-> Deny[Reject without domain mutation]
    G2 -. Failure .-> Deny
    G3 -. Failure .-> Deny
    G5 -. Failure .-> Deny
```

### 5.2 Authentication and session state

Use cryptographically random opaque browser tokens and store only token digests in `auth_sessions`. A Flask-Login identity or signed cookie alone is insufficient for revocation. Full authorization depends on the server record and current `users.auth_version`. Store `mfa_verified_at`, phase, issue/last-seen/expiry/step-up times on the server; a client-provided `mfa_verified` flag has no authority.

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> PendingPassword: valid password and replacement required
    Anonymous --> PendingMFA: valid password and admin MFA required
    Anonymous --> Full: valid password and no pending requirement
    PendingPassword --> PendingMFA: replacement complete and admin MFA required
    PendingPassword --> Full: replacement complete and no MFA requirement
    PendingMFA --> Full: enrolled and verified TOTP
    Full --> Full: successful operation-specific step-up
    PendingPassword --> Revoked: logout, reset or expiry
    PendingMFA --> Revoked: logout, reset or expiry
    Full --> Revoked: logout, reset, role change, disable or expiry
    Revoked --> Anonymous: new authentication required
```

Admin MFA is required for both `super_admin` and `academic_admin`. First-time setup stores an encrypted pending secret and requires a valid TOTP before enabling it; a QR display alone does not enroll MFA. Prevent reuse of an accepted time step atomically across workers, bound drift and rate-limit attempts. Keys stay outside the database and images; record key version for controlled rotation. Recovery uses approved school-assisted identity verification or hashed one-use recovery codes; no raw codes or secret in audit, URLs, exports or logs.

Rotate the session token after password verification, phase transitions and fresh authentication. Logout is a CSRF-protected POST that revokes the server session. Password reset, account disablement and role changes revoke existing sessions/increment the auth version. Protect the last active super admin under concurrent writes.

The requested idle timeout is **20 minutes**; the V2 proposed absolute timeout is **8 hours**, and step-up freshness is **300 seconds**. At the boundary (`elapsed >= limit`) authentication/freshness expires. Background polling must not keep an otherwise idle session alive indefinitely. Server-side last-activity updates need a tested strategy that does not shorten or extend the specified interval unexpectedly. D-12 ratifies the limits and User-Agent mismatch behavior. A stolen token plus matching User-Agent can still impersonate a session, so the fingerprint is only an additional signal.

| Route classification | Allowed behavior |
|---|---|
| Public | Minimal health, login form/POST, explicit one-time reset entry, packaged static assets |
| Pending password | Own password replacement, logout and required safe assets only |
| Pending MFA | Own setup/verify/recovery phase endpoints and logout only |
| Full | Declared role routes with object policy; step-up where required |

Reset entry is public only in the sense that it can validate a high-entropy, purpose-bound, expiring token. It must not reveal an account's existence or grant academic access. Tokens are stored as digests and consumed once under lock. Login/reset responses are generic; throttling is shared across workers and accounts/sources without a permanent lockout attack. Do not use process-local counters as the sole rate limit.

### 5.3 Step-up and object-policy contracts

Sensitive actions include role changes, account disable/reset, MFA recovery, verified guardian grant/revoke, policy freeze, publication/term lock and approved corrections/unlock. D-08/D-12 approve the final list. In this design “unlock” means entering a controlled correction workflow; it never reopens arbitrary historical editing.

Step-up receives a server-validated action identifier and same-origin confirmation destination. After proof, show the intended action and reason again. On the new unsafe request, recheck CSRF, session, permissions, object versions, reason and state. Never store raw pending credentials or replay a previous POST. Bind proof to the actor/session and operation; invalidate it on role/authentication changes.

| Contract in `app/security/policies.py` | Required checks |
|---|---|
| `can_teacher_manage_slot(actor, slot, session_date, action)` | Teacher role, own dated assignment, same section/curriculum, valid occurrence, held/nonfuture date, edit window and term/session state |
| `can_teacher_grade_assessment(actor, gradebook, assessment, student, action)` | Own assignment at assessment date, matching policy/subject/section, eligible enrollment, allowed score/gradebook state and version |
| `can_user_view_student(actor, student, resource, business_date)` | Self account link, current verified guardian link, academic-admin permission, or narrowly assigned teacher roster/subject fields; never unrestricted student access |
| `can_view_report(actor, student, publication)` | Authorized student/guardian/academic admin; current published snapshot for families; historical revision only academic admin with authorized purpose |
| `can_override(actor, term, correction)` | Academic admin, current step-up, allowed correction target/state, reason, reviewer/approval and matching source revision |

Collection queries are scoped before pagination/counting. Detail reads and writes check the resolved object and allowed fields; nested IDs must all belong together. Recheck guardian grants on every request, including downloads; revocation removes access on the next request without waiting for logout. Historical enrollment eligibility does not imply a currently valid guardian relationship. Use consistent 403/404 behavior without disclosing unrelated records.

## 6. Five-role permission matrix

This matrix preserves V2's proposed separation under D-08. **M** = manage within state/policy; **R** = read the stated scope; **S** = step-up plus required reason/confirmation; **—** = denied. All permissions still require full active authentication and Gate 5. “Self,” “linked” and “assigned” are server-resolved relationships, not request parameters.

| Resource / action | `super_admin` | `academic_admin` | `teacher` | `student` | `parent` |
|---|---|---|---|---|---|
| Own password, locale, logout | M self | M self | M self | M self | M self |
| Account provisioning and metadata | M | —; request through super admin | — | — | — |
| Role change, disable, credential reset/recovery | M/S | — | — | — | — |
| Redacted audit/security viewer | R | —; own workflow history only | — | — | — |
| Identity/security dashboard | R | — | — | — | — |
| Years, terms, curricula, subjects, rooms, sections | — | M | R assigned context | R own context | R linked context |
| School presentation settings | — | M allowlisted fields | R rendered content | R rendered content | R rendered content |
| Student/teacher/guardian profiles | R account metadata only | M minimum necessary | R assigned roster minimum | R self | R linked minimum |
| Verify/revoke guardian authority | — | M/S | — | — | R own linked list |
| Enrollment, transfer, withdrawal, progression | — | M | R assigned roster | R self | R linked |
| Teaching assignments, timetable, calendar | — | M | R assigned | R self | R linked |
| Draft attendance and submit | — | R monitor | M assigned date/window | — | — |
| Finalized attendance and summaries | — | R | R assigned scope | R self | R linked |
| Locked attendance correction/cancellation exception | — | M/S | — | — | — |
| Grading policy and assessment definitions | — | M; freeze S | R assigned | R published summary | R published linked summary |
| Draft scores and gradebook submission | — | R/review | M assigned | — | — |
| Approve/return gradebook | — | M; reason on return | — | — | — |
| Publish results / lock term | — | M/S | — | — | — |
| Correct approved/published results / controlled unlock | — | M/S | — | — | — |
| Published subject results | — | R | R assigned subject only | R self | R linked |
| Individual full report PDF | — | R/export audited | — | R self current | R linked current |
| Previous publication revision | — | R authorized history | — | — | — |
| Academic dashboards/search/CSV summaries | — | R scoped/export audited | R own tasks, no bulk export | R self | R linked |
| CSV onboarding (P1) | — | M preview/commit | — | — | — |
| Leave requests (P1) | — | M review | R assigned approved context | M self | M linked |
| Announcements (P1) | — | M scoped | R recipient | R recipient | R recipient |
| Class PDF batch (P1) | — | R/export each authorized record | — | — | — |
| Short-course setup/results (P1) | — | M approved policy | M assigned marks | R own published | R linked published |
| Database migration/backup | — | — | — | — | — |

Infrastructure tasks require separately authorized operator credentials. No automatic `super_admin` override, production role switcher or break-glass academic access is included. A role/profile conversion must preserve compatibility; disable/reprovision through the verified process where a safe conversion is undefined. Any future permission change is an explicit D-08 revision with negative authorization tests.

## 7. Database model and full core ERD

This is a proposed logical/physical contract, not generated migration SQL. The diagrams split the core model for readability; repeated entity names denote the same table. `||` means exactly one, `o|` zero or one, and `o{` zero or many. A profile's account is nullable and unique. Each nonnullable FK belongs to exactly one parent; actor FKs for system/security events may be null. Audit target IDs and typed correction targets are logical references validated by services, not fictitious polymorphic database FKs.

### 7.1 Identity, profiles and configuration

```mermaid
erDiagram
    USER ||--o{ AUTH_SESSION : owns
    USER ||--o{ ACTIVATION_TOKEN : receives
    USER o|--o| STUDENT_PROFILE : optional_login
    USER o|--o| TEACHER_PROFILE : optional_login
    USER o|--o| GUARDIAN_PROFILE : optional_login
    GUARDIAN_PROFILE ||--o{ GUARDIAN_LINK : authorized_guardian
    STUDENT_PROFILE ||--o{ GUARDIAN_LINK : authorized_child
    USER o|--o{ GUARDIAN_LINK : verifies
    USER o|--o{ AUDIT_LOG : actor
    USER ||--o{ SCHOOL_SETTING : last_editor
    USER {
        bigint id PK
        string login_normalized UK
        string role
        string password_hash
        int auth_version
        boolean is_active
        timestamptz deleted_at
    }
    AUTH_SESSION {
        bigint id PK
        bigint user_id FK
        string token_digest UK
        string phase
        timestamptz mfa_verified_at
        timestamptz step_up_at
        timestamptz revoked_at
    }
    ACTIVATION_TOKEN {
        bigint id PK
        bigint user_id FK
        string token_digest UK
        string purpose
        timestamptz expires_at
        timestamptz used_at
    }
    STUDENT_PROFILE {
        bigint id PK
        bigint user_id FK,UK
        string student_code UK
        string full_name_kh
        string full_name_en
    }
    TEACHER_PROFILE {
        bigint id PK
        bigint user_id FK,UK
        string teacher_code UK
    }
    GUARDIAN_PROFILE {
        bigint id PK
        bigint user_id FK,UK
        string guardian_code UK
    }
    GUARDIAN_LINK {
        bigint id PK
        bigint student_id FK
        bigint guardian_id FK
        bigint verified_by FK
        string status
        timestamptz verified_at
        timestamptz revoked_at
    }
    SCHOOL_SETTING {
        string key PK
        jsonb value
        bigint updated_by FK
        int version
    }
    AUDIT_LOG {
        bigint id PK
        bigint actor_user_id FK
        string action
        string target_type
        string target_id
        jsonb before_data
        jsonb after_data
        timestamptz created_at
    }
```

The profile/account relationship additionally requires role compatibility across all profile tables: a student account cannot simultaneously be linked to a teacher or guardian profile. Enforce this transactionally under the user lock, with a reviewed database constraint-trigger strategy if needed; three separate unique FKs alone do not enforce the cross-table invariant. Unverified guardian links cannot authorize access even if they exist.

### 7.2 Academic structure, enrollment, timetable and attendance

```mermaid
erDiagram
    ACADEMIC_YEAR ||--o{ TERM : contains
    GRADE_LEVEL ||--o{ CURRICULUM : versions
    CURRICULUM ||--o{ CURRICULUM_SUBJECT : offers
    SUBJECT ||--o{ CURRICULUM_SUBJECT : appears_in
    TERM ||--o{ CLASS_SECTION : contains
    CURRICULUM ||--o{ CLASS_SECTION : followed_by
    CLASSROOM o|--o{ CLASS_SECTION : default_room
    TEACHER_PROFILE o|--o{ CLASS_SECTION : homeroom_teacher
    STUDENT_PROFILE ||--o{ ENROLLMENT : placements
    CLASS_SECTION ||--o{ ENROLLMENT : roster_segments
    USER ||--o{ ENROLLMENT : created_by
    STUDENT_PROFILE ||--o{ PROGRESSION : reviewed_annually
    ACADEMIC_YEAR ||--o{ PROGRESSION : source_year
    ENROLLMENT o|--o| PROGRESSION : destination_placement
    USER ||--o{ PROGRESSION : reviewed_by
    TEACHER_PROFILE ||--o{ TEACHING_ASSIGNMENT : teaches
    CLASS_SECTION ||--o{ TEACHING_ASSIGNMENT : assigns
    CURRICULUM_SUBJECT ||--o{ TEACHING_ASSIGNMENT : subject_offering
    TEACHING_ASSIGNMENT ||--o{ TIMETABLE_SLOT : scheduled_as
    CLASSROOM ||--o{ TIMETABLE_SLOT : occupied_by
    TERM ||--o{ CALENDAR_EVENT : calendar
    CLASS_SECTION o|--o{ CALENDAR_EVENT : optional_section_scope
    TIMETABLE_SLOT ||--o{ ATTENDANCE_SESSION : dated_occurrence
    USER o|--o{ ATTENDANCE_SESSION : submitted_by
    ATTENDANCE_SESSION ||--o{ ATTENDANCE_RECORD : marks
    ENROLLMENT ||--o{ ATTENDANCE_RECORD : eligible_segment
```

Every attendance record belongs to exactly one enrollment segment and one dated session. The enrollment's section must match the slot's assignment section on that date. Profile archival cannot remove a historical mark. Whole-school events are expanded to all applicable term/section scopes by the calendar service; the existing `term_id` model must not accidentally limit a holiday to a single overlapping intake.

### 7.3 Grading, publication and correction

```mermaid
erDiagram
    TERM ||--o{ GRADING_POLICY : policy_versions
    GRADING_POLICY o|--o| TERM : selected_policy
    USER o|--o{ GRADING_POLICY : approved_by
    GRADING_POLICY ||--o{ POLICY_SUBJECT : coefficients
    CURRICULUM_SUBJECT ||--o{ POLICY_SUBJECT : configured_offering
    POLICY_SUBJECT ||--o{ ASSESSMENT : common_definitions
    TEACHING_ASSIGNMENT ||--o{ GRADEBOOK : assigned_gradebooks
    GRADING_POLICY ||--o{ GRADEBOOK : follows
    USER o|--o{ GRADEBOOK : submitted_by
    USER o|--o{ GRADEBOOK : reviewed_by
    GRADEBOOK ||--o{ STUDENT_SCORE : records
    ASSESSMENT ||--o{ STUDENT_SCORE : scored_against
    STUDENT_PROFILE ||--o{ STUDENT_SCORE : receives
    ENROLLMENT ||--o{ STUDENT_SCORE : eligibility_evidence
    USER ||--o{ STUDENT_SCORE : recorded_by
    TERM ||--o{ RESULT_PUBLICATION : publication_history
    RESULT_PUBLICATION o|--o| TERM : current_publication
    RESULT_PUBLICATION o|--o| RESULT_PUBLICATION : previous_revision
    USER ||--o{ RESULT_PUBLICATION : created_by
    USER o|--o{ RESULT_PUBLICATION : approved_by
    RESULT_PUBLICATION ||--o{ TERM_RESULT : includes
    STUDENT_PROFILE ||--o{ TERM_RESULT : result_history
    TERM ||--o{ TERM_RESULT : term_context
    GRADING_POLICY ||--o{ TERM_RESULT : exact_policy
    CLASS_SECTION ||--o{ TERM_RESULT : rank_cohort
    TERM_RESULT ||--o{ TERM_RESULT_SUBJECT : subject_snapshots
    CURRICULUM_SUBJECT ||--o{ TERM_RESULT_SUBJECT : offering_provenance
    TERM ||--o{ CORRECTION_REQUEST : affected_term
    USER ||--o{ CORRECTION_REQUEST : initiated_by
    USER o|--o{ CORRECTION_REQUEST : reviewed_by
    RESULT_PUBLICATION o|--o{ CORRECTION_REQUEST : base_publication
    RESULT_PUBLICATION o|--o{ CORRECTION_REQUEST : applied_publication
```

Selected-policy and current-publication pointers are nullable during setup. Composite constraints/service checks ensure their referenced records belong to the same term. A published revision is immutable; changing the term's current pointer does not edit or delete the previous publication. The proposed linear history permits at most one published successor per previous publication; competing corrections must rebase onto the current revision before application.

**Stage 6C implemented subset:** Revision 0010 adds `ResultPublication`, `TermResult`, `TermResultSubject` and indexed `Term.current_publication_id`. Initial revision 1 only is allowed; `previous_publication_id` stays NULL and published pointer replacement is blocked. Creator/auth-version, 15-minute expiry, idempotency key, source digest, expected term version, bounded context/identity/attendance/assessment snapshots and mandatory reason are persisted. Proposals are immutable; snapshots have SELECT/INSERT-only runtime grants. Stage/publish, complete-cohort/subject/score/attendance and matching locked-pointer guards run in PostgreSQL; deferred constraints require publication and pointer to commit together. Snapshot term average is Numeric(5,2); subject average has a Numeric(24,20) projection plus canonical full-precision Decimal text in evidence, used for PDF/review display; coefficient is Numeric(12,4). Published correction-request links, successor revisions and history download dispatch remain planned. [Exact migration and limits](docs/STAGE_6C_REPORTS.md#snapshot-and-pdf-contract).

### 7.4 Conventions and lifecycle fields

Use `snake_case` for Python/table/column names and `PascalCase` for models. Proposed PKs are generated `bigint` identities; choose once before migration approval. Human student/teacher/login codes are separate stable unique identifiers, never authorization tokens. Use database sequences or another transactional code allocator, never `MAX(code)+1`.

Mutable tables have `created_at`, `updated_at` and an integer `version` where stale writes matter. FKs preserve academic history with `RESTRICT`/`NO ACTION`; no cascading deletion of users, enrollments, scores, attendance, policy or results. Ordinary removal of users/profiles/reference records uses `is_active=False`, `deleted_at` and an audit reason. `deleted_at IS NOT NULL` implies inactive; temporary suspension may be inactive without deletion. Restoration is an explicit audited action. Domain status determines academic lifecycle independently: completed/withdrawn segments still establish historical eligibility. Frozen policies, published snapshots and audit rows are append-only and are never “soft deleted” to conceal history. Any later retention purge requires a separately approved operator procedure under D-07/D-15.

Proposed numeric storage follows doc 04: scores `NUMERIC(12,4)`, weights `NUMERIC(7,4)`, coefficients `NUMERIC(10,4)`, published percentage `NUMERIC(5,2)`. Validate precision before database assignment; reject unsupported excess precision instead of relying on implicit database rounding. D-05 approves scale and rounding. Reject NaN/infinity and malformed numeric input. Frozen rules and source detail retain enough precision to reproduce the issued result.

### 7.5 Core data dictionary and constraints

Names below map to the ERD's singular model labels. All FK columns require an index where used in joins/scoped lookups. Actor references always point to `users`, and profile references always point to their separate profile table.

| Table / model | Required data and references | Key invariants |
|---|---|---|
| `users` / User | Stable user code, normalized login, role, password hash, active/removal state, `must_change_password`, encrypted MFA secret/key version, MFA enabled/last accepted step, `auth_version` | Unique code/login; exactly one of five roles; no plaintext secret; last active super admin survives concurrent changes |
| `auth_sessions` / AuthSession | User FK, unique token digest, phase, issued/last-seen/absolute expiry, MFA/step-up times, action binding, auth version, minimized UA fingerprint, revoked time | Full phase only after all requirements; server-enforced expiry/revocation; no raw browser token stored |
| `activation_tokens` / ActivationToken | User/issuer FKs, token digest, salted-hash fingerprint, purpose, auth version, created/expiry/consumed/revoked times | Stage 4: one-use 24-hour temporary credential; immutable history; no plaintext credential storage/export/logs |
| `admin_actions` / AdminAction | Actor FK/auth version, kind, target FK/security version, validated JSONB payload, creation/expiry/execution times | Stage 4: immutable ten-minute intent, actor-owned action-bound step-up, explicit single execution, atomic audit |
| `student_profiles` / StudentProfile | Stable student code, nullable unique user FK, Khmer/optional English names, minimal demographics, nullable phone/email contact fields (0006), lifecycle/removal state | Independent of login; preserved through transfer, graduation or account disablement |
| `teacher_profiles` / TeacherProfile | Stable teacher code, nullable unique user FK, names, nullable gender/phone/email, active/removal state | Compatible teacher account; no payroll/HR scope |
| `guardian_profiles` / GuardianProfile | Stable guardian code, nullable unique user FK, names, nullable phone/email, active/removal state | Compatible parent account; contact/name is not proof of authority |
| `guardian_links` / GuardianLink | Student/guardian FKs, relationship, status, verifier user FK, verified/revoked times | Partial unique active pair; active authority requires verified evidence and eligible profiles; revocation preserves history |
| `school_settings` / SchoolSetting | Unique key, typed/validated JSONB value, editor user FK, version | Proposed addition to doc 04; allowlist keys such as bilingual school name/report heading; no passwords, grants or mutable academic thresholds |
| `academic_years` / AcademicYear | Unique code, label, start/end-exclusive dates, current flag, state | Nonempty interval; partial unique current flag; overlapping years rejected unless explicitly approved |
| `terms` / Term | Year FK, code, program type, dates, state, selected grading-policy FK, current-publication FK | Unique year/code; within year; K–12 semesters cannot overlap; pointers belong to term; lock checked on all dependent writes |
| `grade_levels` / GradeLevel | Unique code, bilingual labels, primary/lower/upper level, ordinal, active state | Requested grades 1–12 configured from approved school input |
| `curricula` / Curriculum | Grade-level FK, stream code, version/effective date, active state | Unique grade/stream/version; preserve referenced versions; no retroactive stream conversion |
| `subjects` / Subject | Stable unique code, bilingual names, active state | No global coefficient or score maximum |
| `curriculum_subjects` / CurriculumSubject | Curriculum/subject FKs, required flag | Unique curriculum/subject; immutable historical offering references |
| `classrooms` / Classroom | Unique room code, label, positive capacity, active state | Capacity changes cannot invalidate occupied intervals; preserve historical capacity evidence where relevant |
| `class_sections` / ClassSection | Term/curriculum FKs, code, Khmer/optional English display names, optional homeroom teacher/default room FKs, positive max students, status | Unique term/code; effective capacity uses approved room/section limits; no archive with unresolved active placements/assignments |
| `enrollments` / Enrollment | Student/section FKs, `[start_date,end_exclusive)`, status, reason, creator user FK | Within term; no overlapping K–12 placement; capacity checked for every intersecting period; historical segments retained |
| `progressions` / Progression | Student/source-year FKs, decision, reviewer user FK/time, evidence reference, reason, optional unique destination-enrollment FK | Unique student/source year; explicit promote/repeat/graduate/withdraw decision; idempotent placement creation |
| `teaching_assignments` / TeachingAssignment | Teacher/section/curriculum-subject FKs, effective interval, status | Subject belongs to section curriculum; within term; no overlapping primary assignment for section/subject |
| `timetable_slots` / TimetableSlot | Assignment/room FKs, weekday 0–6, start/end local time, effective dates, status, nullable unique `replaces_slot_id` self-FK (0007) | Positive time interval, no overnight lesson; dates within assignment; no teacher/room/section conflict across actual recurrence dates; linked future revisions preserve historical prefixes |
| `calendar_events` / CalendarEvent | Term FK, optional section FK, event type/title, date interval, cancellation flag/state | Section belongs to term; scope explicit; historical cancellation is a correction, not deletion |
| `attendance_sessions` / AttendanceSession | Slot FK, local date, scheduled end UTC, draft/submitted/locked/cancelled state, version, submitter user FK/time, grading_policy_id FK | Unique slot/date; dated eligibility; complete roster before submit; Stage 6A requires compatible frozen policy, legacy NULL provenance blocks mutation/counting |
| `attendance_records` / AttendanceRecord | Session/enrollment FKs, mark, bounded remark, version | Unique session/enrollment; matching section/date; unmarked distinct from absent; locked corrections traceable |
| `grading_policies` / GradingPolicy | Term FK, version/state, thresholds JSONB, pass/attendance rules, rounding/tie/cohort rule, approver user FK, frozen time | Unique term/version; complete validated rules; immutable when frozen; proposed policy snapshot also includes attendance edit-window parameters |
| `policy_subjects` / PolicySubject | Policy/curriculum-subject FKs, positive coefficient, required flag | Unique policy/offering; complete required offering set |
| `assessments` / Assessment | Policy-subject FK, code/kind/name, local assessment date, positive maximum, positive weight | Unique policy-subject/code; date in term; common definition across sections; weights total exactly 100 per policy subject before freeze |
| `gradebooks` / Gradebook | Assignment/policy FKs, draft/submitted/returned/approved state, version, submitter/reviewer user FKs/times, return reason | Unique assignment/policy; matching term/subject; submitted/approved teacher read-only; permitted review transitions only |
| `student_scores` / StudentScore | Gradebook/assessment/student/enrollment FKs, recorded/missing/absent/exempt state, nullable score, version, recorder user FK/time | Unique student/assessment; recorded numeric 0..maximum; nonrecorded has no numeric value; matching dated eligibility and policy |
| `result_publications` / ResultPublication | Term FK, revision/state, creator/approver user FKs, publish time, previous-publication FK, idempotency key, reason | Unique term/revision and operation key; one published successor per previous revision; immutable once published |
| `term_results` / TermResult | Publication/student/term/policy/cohort-section FKs, average, letter/pass status, rank/cohort size, attendance/identity snapshots, remarks, issue time | Unique publication/student; matching term/curriculum; complete snapshot; no provisional official rank |
| `term_result_subjects` / TermResultSubject | Result/curriculum-subject FKs, subject-name snapshot, coefficient, average, assessment detail JSONB | Unique result/offering; source scores, maxima, weights and versions reproducible; immutable |
| `correction_requests` / CorrectionRequest | Stage 6A/6B: typed attendance target_id or target_score_id FK, term/prior-correction FKs, expected record plus session/gradebook versions, old_data/proposed_change JSONB, reason/state, creator/auth version/reviewer/times, 15-minute expiry | Exactly one typed target; immutable creator-owned proposals/applied overlays; original records preserved. Score amendments require submitted books in open unpublished terms; publication revisions remain planned |
| `audit_logs` / AuditLog | Optional actor user FK, action, target type/ID, before/after JSONB, reason, request/correlation ID, UTC time, minimal source context | Runtime INSERT and necessary SELECT only; no UPDATE/DELETE/TRUNCATE; field allowlist and redaction; atomic with domain write |

Stage 2 reconciles and implements the selected grading-policy pointer and SchoolSetting key contract under the user’s explicit architecture choice. Publication/current-publication and correction base/applied pointers and idempotency keys remain future work under D-08/D-15 and must be reconciled with their actual tables before those migrations. An audit record's before/after payload covers changed allowed fields, not an entire ORM object's serialization.

### 7.6 Database enforcement and concurrent writes

Use database `NOT NULL`, FKs, unique/partial unique constraints and row-local checks for positive capacities, valid states, date bounds and numeric validity. Cross-table checks such as score ≤ referenced maximum, term containment, role/profile compatibility and aggregate weights require validated service transactions plus reviewed triggers where database enforcement is needed; a row-local `CHECK` cannot be assumed to validate another table. SQLAlchemy validators alone are insufficient.

Proposed locking strategy: use PostgreSQL row locks on existing parent/resource rows, then re-read at READ COMMITTED before deciding. All writers, including imports, provisioning and correction paths, must use the same service protocol. The lock order is documented centrally before implementation: identity coordination/user locks when applicable; terms sorted by ID; student profiles sorted by ID; teaching resources sorted by a fixed type order and ID; operational rows in PK order. Never acquire the same resources in a different order on another path. Avoid process-local locks across Gunicorn workers.

| Race / invariant | Transaction contract |
|---|---|
| Last active super admin | Serialize admin membership/status changes using an existing coordination row or reviewed transaction advisory lock; re-count under the lock; never lock only the target account |
| Last seat / duplicate enrollment | Lock student and involved term/section/capacity resources; calculate maximum simultaneous enrollment across the proposed interval; transfer closes/opens segments in the same transaction |
| Teacher/room/section collision | Lock both old and new affected resources for edits, across all overlapping terms/intakes; requery shared recurrence dates and half-open times; insert only after recheck |
| Duplicate session/mark/score | Database unique keys, plus dated roster/assessment checks; return conflict on concurrent duplicate |
| Lost draft update | Match expected version in UPDATE and increment it; zero rows changed is a 409 conflict, not silent overwrite |
| Submit/publish versus score edit | Both lock the term and relevant source/version resources in the agreed order; publication recomputes from consistent approved sources |
| Two publications/corrections | Lock term/current pointer and correction, compare base revision/source versions, enforce uniqueness/idempotency, publish one coherent result revision |
| TOTP/token reuse | Lock user/token or perform conditional atomic update; only one acceptance/consumption can commit |

For overlapping enrollments/assignments, a PostgreSQL range exclusion constraint may supplement locks after its denormalized keys and extension requirements are reviewed. Do not silently add an extension or assert that simple UNIQUE constraints prevent interval overlap. Verify these invariants with two actual PostgreSQL connections; SQLite is not evidence.

Index planned access paths: enrollment by student/section and date interval; assignments by teacher and section/subject; slots by room/weekday; sessions by slot/date; records by enrollment; scores by gradebook and student/assessment; results by publication/student and term/student; audit by UTC time, actor and target. Inspect query plans using the agreed synthetic workload. Do not add indiscriminate JSONB indexes to sensitive audit payloads.

### 7.7 Conditional extensions

FR-36–FR-39 preserve the V2 proposals: `import_jobs` bind a bounded expiring preview to its creator and input digest; `leave_requests` reference student/applicant/reviewer and effective dates; `announcements` have explicit `announcement_targets`; `notification_reads` is unique announcement/user. Batch PDFs derive from publications and need no public file table. The explicitly requested Stage 5B implements only CSV import jobs; the other P1 workflows remain deferred.

The following **short-course candidate ERD** makes the requested second track reviewable without overloading K–12 grade levels. It is not an approved migration plan or a replacement for the D-14 review. Each new intake snapshots an approved course/module policy; changes produce a new version.

```mermaid
erDiagram
    COURSE_PROGRAM ||--o{ COURSE_MODULE : defines
    COURSE_PROGRAM ||--o{ SHORT_COURSE_INTAKE : offered_as
    TERM ||--o| SHORT_COURSE_INTAKE : candidate_calendar_link
    SHORT_COURSE_INTAKE ||--o{ COURSE_ENROLLMENT : accepts
    STUDENT_PROFILE ||--o{ COURSE_ENROLLMENT : participates
    SHORT_COURSE_INTAKE ||--o{ COURSE_ASSIGNMENT : module_teaching
    COURSE_MODULE ||--o{ COURSE_ASSIGNMENT : taught_module
    TEACHER_PROFILE ||--o{ COURSE_ASSIGNMENT : assigned_teacher
    COURSE_ASSIGNMENT ||--o{ COURSE_SLOT : scheduled_as
    CLASSROOM ||--o{ COURSE_SLOT : uses
    COURSE_SLOT ||--o{ COURSE_ATTENDANCE_SESSION : dated_occurrence
    COURSE_ATTENDANCE_SESSION ||--o{ COURSE_ATTENDANCE_RECORD : marks
    COURSE_ENROLLMENT ||--o{ COURSE_ATTENDANCE_RECORD : eligible_participant
    SHORT_COURSE_INTAKE ||--o{ COURSE_POLICY : policy_versions
    COURSE_POLICY ||--o{ COURSE_POLICY_MODULE : configures
    COURSE_MODULE ||--o{ COURSE_POLICY_MODULE : module_policy
    COURSE_POLICY_MODULE ||--o{ COURSE_ASSESSMENT : defines
    COURSE_ASSIGNMENT ||--o{ COURSE_GRADEBOOK : assigned_gradebook
    COURSE_POLICY ||--o{ COURSE_GRADEBOOK : follows
    COURSE_GRADEBOOK ||--o{ COURSE_SCORE : contains
    COURSE_ASSESSMENT ||--o{ COURSE_SCORE : assesses
    COURSE_ENROLLMENT ||--o{ COURSE_SCORE : receives
    SHORT_COURSE_INTAKE ||--o{ COURSE_PUBLICATION : revisions
    COURSE_PUBLICATION o|--o| COURSE_PUBLICATION : previous_revision
    COURSE_PUBLICATION ||--o{ COURSE_RESULT : publishes
    COURSE_ENROLLMENT ||--o{ COURSE_RESULT : participant
    COURSE_POLICY ||--o{ COURSE_RESULT : frozen_policy
    COURSE_RESULT ||--o{ COURSE_MODULE_RESULT : contains
    COURSE_MODULE ||--o{ COURSE_MODULE_RESULT : outcome_for
```

Each candidate has an identity PK and the FK relationships shown; mutable/immutable conventions and actor audit requirements match the core. Proposed short-course contracts are:

| Candidate entities | Fields and invariants to review under D-14 |
|---|---|
| CourseProgram, CourseModule | Stable program code/version, bilingual labels; module belongs to program; unique program/version/module code; no K–12 grade-level FK |
| ShortCourseIntake | Program FK, optional unique term FK, code, effective dates, capacity/state, selected-policy/current-publication pointers constrained to this intake |
| CourseEnrollment | Intake/student FKs, effective placement dates/status; duplicate/overlap and capacity checks inside intake; simultaneous K–12/course participation only under approved policy |
| CourseAssignment, CourseSlot | Intake/module/teacher FKs and assignment dates; slot assignment/room FKs, weekday/local times/effective dates; module belongs to intake program |
| CourseAttendanceSession, CourseAttendanceRecord | Unique slot/date session; unique session/enrollment mark; same intake and dated eligibility; unmarked, submission, locking and correction rules explicitly configured |
| CoursePolicy, CoursePolicyModule | Unique intake/version; frozen percentage/pass-fail scheme, completion threshold, missing-score/rounding/attendance rules; unique policy/module configuration; no inherited K–12 coefficients |
| CourseAssessment | Policy-module FK, unique code, date, positive maximum/weight; normalized module weights validated when percentage assessment is used |
| CourseGradebook, CourseScore | Unique assignment/policy book; submission/review states; score references book/assessment/enrollment and version; unique enrollment/assessment, separate recorded/missing/absent/exempt states |
| CoursePublication | Intake FK, revision, previous-publication FK, creator/reviewer, issue time, reason, idempotency key; one current linear published history per intake |
| CourseResult, CourseModuleResult | Unique publication/enrollment result with exact policy FK, identity/attendance/completion snapshot; unique result/module outcome with percentage/pass-fail and assessment provenance; no cross-program rank |

One shared scheduling conflict service must check K–12 and course slots for common teachers/rooms, using the same resource locks. The optional term link must not impose a K–12 semester calendar on flexible intakes; D-14 must decide whether terms generalize or intakes own their calendar. Course publication/correction uses the same staged review, immutable full-intake revision and audit contract as K–12, with a typed course correction record proposed during schema review. Actor user references and the audit log remain shared. This candidate supplies relationships and invariants for review; storage reuse versus separate course tables, calendar cancellation integration and certificate layout are unresolved implementation choices, not permission to migrate an unapproved extension.

## 8. Business services, transactions and historical integrity

### 8.1 Service transaction and audit contract

Routes validate request shape and call an authorized service with the server-derived actor. The service owns one transaction: acquire locks, reauthorize current objects/state, validate, write domain data, call `audit_service.log_audit()`, flush/check constraints, then commit. The helper adds the audit row to the existing SQLAlchemy session and never commits independently. Any failure rolls back both domain and audit changes. Return a stable conflict/validation response without raw SQL or stack traces.

Audit every creation, update, soft deactivation, link grant/revoke, enrollment/assignment/schedule change, attendance/score change, policy freeze, approval/publication, correction and security/account change. Record actor, action, object reference, allowlisted before/after fields, reason when required, UTC time and request ID. Exclude passwords/hashes, session/reset/activation/CSRF tokens, TOTP secrets/codes, encryption keys, connection strings and complete child-data payloads. Operational session touches and throttling counters use bounded technical telemetry rather than full PII-bearing domain diffs.

Failed login/authorization events cannot be inserted in a transaction that is subsequently rolled back and then claimed as durable evidence. Log these through a separate redacted security-event transaction with rate limits. A failed operation's event must never say its domain mutation succeeded. If required audit logging is unavailable, reject the sensitive operation. PDF/CSV access is audited before bytes are released; log generation/release status truthfully, not an assertion that a user received/read the file.

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as Route and gates
    participant S as Domain service
    participant A as Audit helper
    participant D as PostgreSQL
    B->>R: Unsafe request, CSRF, expected version, reason
    R->>R: Validate session, role, preliminary scope and step-up
    R->>S: Server actor and validated command
    S->>D: BEGIN and deterministic locks
    S->>S: Recheck object scope, state, versions and rules
    S->>D: Domain writes
    S->>A: log_audit within current transaction
    A->>D: INSERT allowlisted audit event
    alt All constraints and audit succeed
        S->>D: COMMIT
        S-->>R: Confirmed result
        R-->>B: Safe response or PRG
    else Any validation, database or audit failure
        S->>D: ROLLBACK domain and audit
        S-->>R: Controlled error
        R-->>B: Validation or conflict response
    end
```

### 8.2 Enrollment, scheduling and attendance

Enrollment capacity considers every intersecting placement interval, not just currently active rows. Transfer is allowed within the same grade/curriculum and term in the MVP: end old placement at date D, start the new at D, validate destination capacity and commit both plus audit. Reject cross-stream or retroactive changes that contradict finalized attendance/score eligibility until an approved reconciliation exists. Withdrawal ends eligibility prospectively and preserves history. Annual progression requires explicit approved annual evidence and a unique student/source-year decision, never automatic promotion from one term average.

A recurring timetable conflict exists only when teacher, room or section is shared, time intervals overlap, and the intersecting effective date interval contains the shared weekday. Adjacent lessons are allowed. Cross-term and future short-course conflicts are checked globally for shared resources. A single cancelled occurrence does not authorize a recurring overlap. Future schedule changes use new effective-dated versions and cannot reinterpret historical attendance.

**Stage 5C implementation:** `schedule_service.py` provides the authorized validator, explicit future assignment creation/listing, atomic slot creation/revision/ending and class/teacher weekly reads/print/CSV for academic admins. `teacher_id` is a TeacherProfile ID; optional validator `start_date/end_exclusive` disambiguate assignment periods. Save repeats advisory checks under the existing global PostgreSQL write lock. New/revised lessons start after the Phnom Penh business date; edits keep the assignment/final date and link a new slot to the closed prefix. Only unused future slots can be fully retired; recorded attendance cannot be excluded or rewritten. Revision 0007 enforces recurrence immutability and rejects unsafe legacy-retirement upgrades/history downgrades. Room capacity must fit the class maximum. Teacher/subject reassignment, calendar cancellations and course slots remain deferred; Stage 6A adds the teacher attendance workspace below. [Stage 5C evidence](docs/STAGE_5C_TIMETABLE.md) records exact APIs, limits, migration and verification.

Attendance sessions represent actual slot/date occurrences. The default mark is `unmarked`; explicit mark-all-present must be reviewable. Drafts do not count as absent or enter official denominators. Submission requires a complete eligible roster. Teachers may edit only their own dated assignment within the policy window and while the term/session state permits it. Proposed 48-hour grace starts at the scheduled end instant; D-04 approves the rule and exact boundary. Missing expected sessions are data-quality alerts, never a hidden way to improve rates.

The proposed percentage is `(present + late) / (present + late + absent + excused) × 100`, unless the frozen policy excludes excused from the denominator. Count only finalized held eligible sessions (submitted or locked); cancelled and draft sessions are excluded. Zero denominator displays N/A. The requested architecture does not approve the demo 80% warning or excused treatment. Locked corrections and cancellation exceptions require academic-admin step-up, a reason, traceable before/after history, and a new publication revision if issued attendance snapshots change.

**Stage 6A implementation:** Teacher reads/opening/marking enforce `can_teacher_manage_slot()` and fresh service authorization. Actual held lessons begin unmarked; explicit bulk marking is review-only; complete reviewed rosters submit atomically with audit. The selected frozen policy is mandatory, with `late_weight=1`, explicit excused handling and a bounded integer edit window; the old draft demo policy is unchanged. New occurrences record their policy FK; legacy NULL provenance fails closed. Expiry is enforced dynamically from scheduled end (strictly before the deadline), without a background state writer. Academic-admin-only immutable, expiring correction proposals use exact-action step-up and preserve original marks through applied overlays. Published/locked terms remain blocked pending publication revisions. Summaries use effective finalized marks, Decimal count-based rates, N/A and missing-data warnings; teacher totals contain only their assigned lessons. Holiday/cancellation setup is absent, so opening requires held/not-holiday confirmation. Revision 0008 pins policy and amendment history. [Stage 6A evidence](docs/STAGE_6A_ATTENDANCE.md) records routes, schema, limits and executed verification.

### 8.3 Grading and publication

**Stage 6B implementation:** The user explicitly approved versioned policy setup/freezing. `grading_service.py` adds demonstration policy/subject/assessment configuration, complete 100% freeze with exact-version step-up, teacher-owned dated gradebooks, draft/submit/return/reopen/approve, submitted-score amendments and academic-only unpublished class previews. Frozen policy coefficients and A–F bands replace global settings. Calculations preserve intermediate Decimal precision, round the final average HALF_UP to 2 decimals, and use term-end enrollment cohorts and competition ranks on complete approved scores. Numeric zero, missing and absent remain distinct; unresolved values block calculation, and exemption/retakes remain disabled. The standalone short-course helper computes weighted percentage/pass-fail only, preserving the prior course-schema deferral.

Revision 0009 extends CorrectionRequest with mutually exclusive score/attendance FKs and source-version fields, enables guarded gradebook review, and pins collected gradebooks to their selected policy. Applied score amendments preserve originals and advance book version before renewed review; exact proposal proof, atomic GRADE_OVERRIDE audit, expiry, stale-base and concurrency checks apply. At the Stage 6B checkpoint, publication/reporting remained deferred; Stage 6C implements initial sample publication as described below. Approved/published score revisions, returning approved books, replacing a selected policy and independent second review remain deferred. Existing attendance proposal routes explicitly reject score proposals. [Stage 6B evidence](docs/STAGE_6B_GRADING.md) records exact APIs, limits, migration and verification. This does not approve D-05/D-08/D-15 or complete G4.

The proposed lifecycle contract makes write availability explicit. State transitions are server-side service operations with audit, never a freely editable status dropdown.

| Aggregate | Normal transitions | Historical boundary |
|---|---|---|
| Term | setup → open → published → locked → archived | Publication requires completeness; published/locked academic source changes use correction workflow; archival does not erase records |
| Policy | draft → frozen | Frozen row immutable; approved rule change creates a new version |
| Attendance session | draft → submitted → locked; approved cancellation → cancelled | Teacher edits submitted marks only within the window while term is open; locked/published effects require correction |
| Gradebook | draft → submitted → approved; submitted → returned → draft | Teacher cannot edit submitted/approved books; an approved unpublished return requires reason and invalidates previews |
| Result publication | staged → published | Published row and its snapshots immutable; term pointer advances only to a complete approved revision |
| Correction | pending → approved → applied, or pending/approved → rejected before application | Rejecting a pending proposal preserves authoritative sources; reversing an applied correction needs another revision |

Freeze a complete term policy before collecting assessed scores: positive maxima/coefficients, assessment weights totaling exactly 100 per subject, thresholds, rounding, missing/absent/exempt rules, cohort date, tie rule and attendance policy. Frozen policy changes require a new reviewed version; no in-place mutation of a referenced frozen row. Mutable SchoolSetting values must not alter calculations or previously issued headings/identity data.

For each assessment, `percentage = score / max_score × 100`. Subject percentage is `Σ(percentage × weight / 100)`. Term percentage is `Σ(subject_percentage × coefficient) / Σ(coefficient)`. Keep full intermediate Decimal precision. Proposed final rounding is HALF_UP to two decimals, with classification and competition rank using the rounded published value; D-05 must approve it.

Synthetic checks: 18/20 at weight 20% plus 64/80 at weight 80% gives 82. Mathematics 82×3, Khmer 76×2 and English 90×1 gives 81.33 after proposed rounding. Competition ties 90,80,80,70 rank 1,2,2,4. These examples validate an implementation against an explicitly chosen demo policy, not MoEYS approval.

Numeric zero is a real score; missing, absent and exempt are distinct states. Unresolved scores block publication. Exemption/reweighting and retakes stay disabled unless their denominator/provenance rules are approved. A common assessment definition follows a student across same-curriculum transfers; the unique student/assessment key prevents double counting. Rank within the approved section/curriculum cohort date, not across unrelated grades or programs.

Gradebooks move `draft → submitted → approved`, with `submitted → returned → draft` when reasons require changes. Teacher writes stop after submission. Returning an approved but unpublished book invalidates pending calculations and requires an audited reason. Publication requires all required books approved, complete scores/attendance, consistent policy and source versions, and authorized preview/review. A transaction creates an immutable publication and student/subject snapshots, advances the term pointer and writes audit. Important operations use unique request keys or equivalent database idempotency constraints.

Snapshots include student identity/code, bilingual school/term/section/subject labels, exact policy version, assessment marks/maxima/weights, coefficients, averages, grade/pass status, cohort/rank, attendance counts/denominator, remarks, revision/issue time, and calculation/template version provenance. Later profile/settings edits must not change an old report's academic content. Store a deterministic template version or approved archival representation if exact historical layout reproduction is required under D-06/D-15.

**Stage 6C implementation:** The user approved publication/snapshot prerequisites and explicitly selected sample reports with live short-course certificates deferred. An academic admin previews the complete ended K–12 term under a selected frozen demo policy. Every term book is approved, all term-end cohorts have resolved scores and complete scheduled attendance, and source versions/values are digested. Preparation creates immutable snapshots and a creator-bound 15-minute proposal with school-provided remarks/reason. Exact proposal step-up precedes explicit confirmation. Publication revalidates sources under the existing shared transaction lock, then atomically publishes revision 1, switches the current pointer, locks the term and writes audit. Retry of the same proposal is idempotent. Initial publication is supported; the following correction/republication design remains unimplemented. [Stage 6C workflow/evidence](docs/STAGE_6C_REPORTS.md).

### 8.4 Corrections and atomic republication

```mermaid
flowchart TD
    Current[Current immutable publication] --> Request[Step-up and reason; stage correction]
    Request --> Review[Review proposed values and all affected cohorts]
    Review -->|Rejected| Keep[Retain current results and source values]
    Review -->|Approved| Lock[Lock term, correction and source versions]
    Lock --> Check{Base publication and permissions still valid?}
    Check -->|No| Rebase[Conflict; rebase and review]
    Check -->|Yes| Apply[Apply source amendment and append audit]
    Apply --> Recompute[Recompute results and all affected ranks]
    Recompute --> Snap[Create complete new publication snapshots]
    Snap --> Commit[Advance current pointer and relock atomically]
    Commit --> History[Old revision retained; families see new current only]
```

Pending correction values reside in a validated correction payload or reviewed staging design, not in already authoritative score rows. The old publication remains current during review. On application, source amendment, affected cohort results/ranks, audit and pointer switch commit together or all roll back. A concurrent correction based on an older publication must be reviewed against the new base.

Because the current pointer is term-wide, a new revision must contain a complete term result set: recompute affected cohorts and copy unchanged immutable snapshots with provenance into the new publication. Publishing only the changed student would make other students disappear from the current result set. Do not overwrite old snapshots or temporarily expose partial revised ranks. D-15 must approve the final mechanism. Any lack of a second independent correction reviewer in a one-admin demo is documented under D-08 rather than represented as four-eyes approval.

Stage 6B's actual policy/assessment/gradebook/review/preview routes live under `/admin/academic`; teacher entry is `/teacher/gradebooks/<book_id>?assessment=<id>`. Freeze confirmation binds both policy ID and optimistic version. Score correction preparation and fresh confirmation are separate typed endpoints. See the [complete Stage 6B route table](docs/STAGE_6B_GRADING.md#routes); that checkpoint enabled no family result route or publication mutation. Stage 6C now adds the scoped routes described in §9.2.

## 9. Route contracts, reports and import flow

Use GET/HEAD only for reads/forms, POST for browser mutations and Post/Redirect/Get after success. PUT/PATCH/DELETE, if later exposed, follow the same CSRF/authorization contract. Every route declares its phase and role metadata; decorators are registered consistently and tested against the actual Flask endpoint map. Forms include expected versions and server validation. Never trust a client actor, role, coefficient, cohort or calculated total.

| Route family / representative action | Phase and role | Service / boundary |
|---|---|---|
| GET `/health`, GET/POST `/auth/login` | Explicit public | Minimal health; password verification/throttling; no config leakage |
| GET/POST `/auth/reset`, `/auth/change-password` | Purpose-bound reset or correct own phase | Single-use proof and controlled recovery; forced replacement |
| GET/POST `/auth/mfa/setup`, `/auth/mfa/verify` | Correct pending admin phase | Own enrollment/verification; never academic access |
| GET/POST `/auth/step-up`; POST `/auth/logout` | Full for step-up; pending/full for logout | Proof and confirmation; server revocation |
| `/super/users`; POST `/<id>/role`, `/<id>/disable`, `/<id>/reset`; GET `/super/audit` | Super admin; sensitive writes S | Identity service; last-admin invariant; redacted read-only audit |
| `/academic/years`, `/terms`, `/curricula`, `/subjects`, `/rooms`, `/sections` | Academic admin | Setup/state/curriculum validation; separate GET and POST actions |
| `/academic/students`, `/teachers`, `/guardians`, `/guardian-links` | Academic admin; verified-link changes S | Profile independence, minimum fields and verified authority |
| POST `/academic/enrollments`, `/<id>/transfer`, `/<id>/withdraw`, `/academic/progressions` | Academic admin | Dated capacity, atomic transfer and explicit annual review |
| `/academic/assignments`, `/calendar`, `/timetable`; GET `/teacher/schedule` | Academic manage / teacher assigned read | Resource conflicts, actual occurrence scope |
| GET/POST `/teacher/attendance/<slot_id>?date=YYYY-MM-DD` | Teacher assigned | Implemented Stage 6A: held confirmation, unmarked draft, review/submit; roster/date/frozen-policy/window checks |
| GET/POST `/admin/academic/attendance/records/<record_id>/correction`; `/attendance/corrections/<correction_id>/confirm` | Academic admin; S on exact confirmation | Implemented Stage 6A: immutable creator-owned proposal; original attendance retained; unpublished open term only |
| `/academic/terms/<id>/policies`, `/assessments`; POST `/freeze` | Academic admin; freeze S | Versioned validated rules |
| GET/POST `/teacher/gradebooks/<id>`; POST `/submit` | Teacher assigned | Eligibility, score states and optimistic version |
| POST `/academic/gradebooks/<id>/review` | Academic admin | Approve/return with reasons and version check |
| GET `/academic/terms/<id>/results/preview`; POST `/publish`, `/lock`, `/corrections` | Academic admin; writes S | Consistent sources, immutable revision, idempotency |
| GET `/academic/results/<student_id>/<term_id>/pdf` | Academic admin | Authorized current or explicitly authorized historical snapshot |
| GET `/portal/overview`, `/schedule`, `/attendance`, `/results`, `/results/<term_id>/pdf` | Student self / parent verified linked | Identity-derived scope; current published results only |
| GET `/academic/exports/...` | Academic admin | Bounded scoped fields/filters; export access audit |
| `/academic/import`; POST `/commit` | Academic admin, P1 | Creator-bound preview, full commit revalidation |

Examples are route contracts, not existing endpoints. Use 400 for malformed input/CSRF, 401 or a safe login redirect for missing authentication, consistent 403/404 for forbidden/missing objects, 409 for stale versions/conflicts and field-level 422 where appropriate for domain validation. Return safe 500 errors with correlation IDs and redacted server logs. Responses containing student data or PDFs use private/no-store caching; never put them on a public static path/CDN cache.

Stage 5C's actual routes are academic-admin-only `/admin/academic/assignments`, `/assignments/new`, `/timetable`, `/timetable/new`, `/timetable/<slot_id>/edit`, `/timetable/<slot_id>/end`, `/timetable/print` and `/timetable/export.csv`. Paths after the first share `/admin/academic`. Slot routes have object guards; all services reauthorize and audit. Print uses an audited HTML view and browser Save PDF; CSV is bounded, BOM-encoded and formula-safe. Ordinary prospective schedule changes use the existing M permission, with no locked-term correction bypass. Local scripts/connects are permitted only on editor/print endpoints. The Stage 5C teacher filter remains an administrator view. Stage 6A implements `/teacher/dashboard`, `/teacher/schedule`, the dated attendance editor and scoped teacher summaries. Academic attendance directory/detail, correction preparation/confirmation and student-term summaries use `/admin/academic/attendance`; see the [complete route table](docs/STAGE_6A_ATTENDANCE.md#routes). Stage 7 adds the student/parent overview, weekly schedule, finalized attendance and published results under `/portal`, using the existing scoped report download. See [Stage 7 behavior and evidence](docs/STAGE_7_PORTAL.md).

### 9.1 Authentication request flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Flask guard and auth routes
    participant I as Identity service
    participant D as PostgreSQL
    B->>F: GET login form
    F-->>B: CSRF-protected form
    B->>F: POST password with CSRF
    F->>I: Validate and throttle credentials
    I->>D: Create pending or full server session; rotate token
    alt Password replacement required
        F-->>B: Restricted replacement form
        B->>F: POST new password with CSRF
        F->>I: Replace hash, revoke old sessions, advance phase
    end
    alt Administrator MFA required
        F-->>B: Phase-restricted MFA setup or verification
        B->>F: POST TOTP with CSRF
        F->>I: Verify and atomically reject replay
        I->>D: Mark full and rotate token
    end
    B->>F: Protected request
    F->>D: Recheck active account, session and auth version
    F->>F: Role, step-up and object policies
    F-->>B: Authorized role-scoped response
```

Every branch can fail without granting a full session. Forced password replacement and MFA must both complete when both are required; the order cannot create an intermediate full phase.

### 9.2 PDF/report boundary

**Stage 6C actual routes and behavior:** `/admin/academic/publications`, `/terms/<term_id>/publication` and `/publications/<publication_id>/confirm` provide review/staging/fresh confirmation; admin paths after the first share `/admin/academic`. Current report lists and `/reports/<result_id>.pdf` exist under `/admin/academic` and `/portal`; the admin also has `/classes/<section_id>/reports.zip`. `report_scope` and `can_user_view_student(..., resource='report')` permit academic admin, exact self, or a live verified guardian link, including retained own historical identity after profile archival. Teachers and super admins cannot download whole-student reports. Each lookup joins the current published snapshot; authorization/session/link/publication are rechecked after rendering, and per-object download audits commit before private no-store bytes are released. Staged results are never downloadable.

The isolated renderer uses only the two hash-verified local Noto Sans Khmer fonts; all other URLs/files and symlinks fail closed. Fingerprinted fixed templates and full-precision snapshot values prevent live profile/calculation changes from rewriting issued reports. A changed renderer/assets contract blocks download pending reviewed version support. PDF bounds: 256 KiB HTML, 8 pages, 8 MiB and 15 seconds; ZIP: 30 reports, 32 MiB and 60 seconds. Linux resource limits and the tested macOS RSS watchdog differ; see [platform limits and evidence](docs/STAGE_6C_REPORTS.md). No general outbound fetch, public report file, merged PDF, official layout claim, live short-course certificate or published revision workflow is added.

```mermaid
sequenceDiagram
    participant B as Student, guardian or academic admin
    participant P as Portal or academic route
    participant A as Policy service
    participant D as PostgreSQL
    participant W as PDF service
    B->>P: Request report for term and selected child if applicable
    P->>A: Session, role, current relationship and requested revision
    A->>D: Scoped current published snapshot lookup
    alt Authorized and published
        D-->>W: Immutable allowlisted snapshot
        W->>W: Render fixed template and local licensed fonts
        W-->>P: Bounded private PDF bytes
        P->>A: Recheck session and relationship before release
        P->>D: Commit redacted report access event
        P-->>B: PDF with private no-store headers
    else Denied, draft or missing
        P-->>B: Consistent non-disclosing error; no PDF generated
    end
```

Render only server-owned templates with escaped snapshot content. A custom resource-fetch policy allows approved local fonts/images/styles from known roots and rejects user-provided HTTP, metadata/internal-network URLs, arbitrary `file://` paths and path traversal. Bound rendering time, memory, input length and temporary files. PDF output must never leak a draft, another student's data or secrets through file fetching. D-06 approves Khmer labels, signatures and format; sample documents must be labeled as samples and must not invent official stamps.

Reports contain school/student identity, year/term/section, subject percentages/coefficients, average/grade, rank/cohort size, attendance counts/denominator, remarks and revision/issue date. Teachers do not receive full family report access merely because they can view one subject. Historical report access is academic-admin only as authorized. The optional batch path applies the same policy to every included student, bounds archive size, uses safe filenames and private expiring storage.

### 9.3 CSV boundary and user interface

**Stage 5B implementation:** The user selected architecture-aligned profiles and non-secret results, and required every row valid. `/admin/academic/import` accepts at most 512 KiB / 200 data rows. `ImportJob` stores creator ID/auth version, raw-input and normalized-payload SHA-256 digests, immutable JSON input/context/reference versions, count, status, UTC creation/15-minute expiry and a non-secret completion result. This uses an authorized server-side job instead of a client-carried preview token; object ID alone confers no access. Invalid previews are rendered without persistence. Limit three unexpired previews per creator. Commit reauthorizes under the shared PostgreSQL write lock, revalidates all rows/reference versions/duplicates/dated capacity and inserts every profile/enrollment/pending link with audits in one transaction. Repeated commit returns the original result. Payload is erased on commit or expiry; `flask purge-import-previews` removes abandoned expired payloads and must be scheduled before operational use. Migration 0006 adds import history/guards and nullable student phone/email and teacher gender; it cannot downgrade populated import/contact history.

Student CSVs select a K–12 term and shared inclusive enrollment dates; class codes resolve within that term. Profile codes allocate sequentially at commit and never reuse archived values. Contact email is optional metadata, never an account login. Duplicate email within the file or existing school profiles, or matching names (plus birth date for students), requires manual review rather than merging. Parent rows resolve `student_user_code` through an active student account to its separate active profile. Each row creates one new guardian profile and a pending link; repeat guardians use the existing linking workflow. Imported links require a school verification reference and attestation before the existing version/action-bound step-up confirmation grants authority. No roles or account credentials are created or exported. Downloaded summaries contain input row number, generated profile code, record IDs and outcome only; release is audited.

P1 import flow: bounded UTF-8-sig upload → normalize/validate each row → show errors and preview → bind preview to actor/input digest/expiry → explicit CSRF-protected commit → reacquire locks and revalidate duplicates, capacity, permissions and versions → all-or-nothing domain+audit transaction. A valid preview is not a reservation or authority to skip final validation. No plaintext password import/export, spreadsheet formulas or unbounded PII in error logs. Spreadsheet exports neutralize leading formula triggers after considering whitespace/control characters and apply proper CSV quoting.

Core UI supports Khmer/English labels, errors, dates, empty states and help text without changing permissions. Test at 360px, 768px and desktop widths; keyboard focus, semantic labels, contrast, 200% zoom and preferably 44px touch targets. Attendance starts unmarked; locked state and stale-edit conflicts are clear. Student/parent portal states include no linked child, no enrollment, no held sessions and no published results. A locale switch or child selector must not become a role/scope bypass. The wireframe role switcher never ships as production authentication.

## 10. Database privileges, deployment and recovery

### 10.1 Database identities

Database roles are not the five application roles. Flask uses one restricted runtime database identity; application policies still enforce each actor's access. The operator provisions database roles outside the web application. No runtime service holds the owner or backup credential.

| Database identity | Allowed purpose | Required restrictions |
|---|---|---|
| `sms_owner` | Own application schema and run reviewed Alembic migrations in a separate job | No ordinary web connection; credentials unavailable to Gunicorn; not a database superuser; runtime cannot inherit or SET ROLE to it |
| `sms_app_user` | CONNECT/required schema USAGE, explicit table SELECT/INSERT/UPDATE and necessary identity-sequence privileges | No schema CREATE, DDL, ownership, role management, grant option, superuser, BYPASSRLS or TRUNCATE; no blanket ALL/future-table grants |
| Restricted backup identity | Read only the objects needed for an approved complete backup | Separate protected credential; no application login, writes or ownership; restore uses a separate operator-controlled target identity |

For `sms_app_user`, explicitly revoke **UPDATE, DELETE and TRUNCATE on `audit_logs`**, and deny equivalent privileges through PUBLIC or inherited roles. Grant INSERT and only the SELECT needed by the authorized audit service/viewer. No DELETE on users or academic/history tables. Published snapshot tables allow SELECT/INSERT without UPDATE/DELETE; freeze/state triggers and narrowly allowed transition paths protect policy/publication data that has both draft and immutable states. No table ownership or trigger-disable authority is granted to runtime.

Stage 1 implements these role-level protections with `scripts/init_db_roles.sql` and `scripts/apply_runtime_grants.sql`. The latter applies the requested CRUD baseline only to an explicit core-table allowlist, immediately revokes historical DELETE and audit/snapshot UPDATE in the same transaction, and grants USAGE/SELECT only on associated sequences. New or unknown tables remain inaccessible. No application table or row-state trigger is created in Stage 1; frozen-row enforcement and domain audit still require later schema/services.

PostgreSQL ownership confers powers that cannot be neutralized merely by revoking table-level privileges from the owner; runtime must therefore be a distinct non-owner role. The audit is append-only against runtime, not tamper-proof against the owner/operator. [PostgreSQL 18 privilege documentation](https://www.postgresql.org/docs/18/ddl-priv.html)

Review default privileges under the actual migration creator; every migration grants only its required runtime operations and verifies that PUBLIC/schema/sequence/function privileges do not reopen a bypass. Reject audit UPDATE/DELETE/TRUNCATE, historical DELETE and schema creation using real `sms_app_user` connections in tests. If future security-definer functions are proposed, review owner, fixed search path and execution grants separately; none is assumed necessary now. Ephemeral-token cleanup/retention is a bounded operator job after policy approval, not an excuse for runtime deletion of history.

### 10.2 Runtime and operational boundary

Run Gunicorn as a non-root container process with bounded workers, connections, timeouts, memory and uploads. Use separate production configuration: debug/testing disabled, secret requirements validated at startup, trusted hosts/proxy hops explicit, no default password and no startup migration as runtime. Keep application source/static files read-only where practical and temporary PDF output private. Do not treat Docker network membership as authorization.

Nginx terminates TLS, limits request sizes/timeouts, strips/replaces untrusted forwarded headers and applies tested security headers: HSTS after HTTPS is verified, CSP with appropriate script/style policy, frame protection, `X-Content-Type-Options: nosniff` and a restrictive referrer policy. Do not log query strings or headers containing credentials/tokens. Ensure health responses reveal no secrets, database details or dependency versions. Detailed diagnostics remain private.

Secrets come from protected mounted files or a deployment secret manager, never source control, images, screenshots, fixtures, audit or credential exports. `.env.example` documents names and harmless placeholders only. Encryption keys must be recoverable through a protected procedure separate from the encrypted database; otherwise a restore can leave MFA secrets unusable. Rotation/revocation must be rehearsed without printing secrets.

Log correlation IDs, safe action/error codes, status and timing. Monitor failed authentication, denied access, DB connection exhaustion, failed audit writes, failed backups and renderer failures using minimized data. No external notification provider or monitoring service is introduced by this document. Deployment and live data use require explicit authorization; this task does neither.

### 10.3 Backup and restore

The V2 proposed targets are daily encrypted backups, 30-day retention, RPO 24 hours and RTO 4 hours; D-12 must ratify them. Store backups off-host with restricted access and protect associated encryption keys independently. Backups contain sensitive school records even if application logs are redacted. Record successful/failed backup status and verify that the artifact can actually be restored.

Restore into a clean isolated database, never over a live target during a drill. Reapply/verify ownership and runtime grants, schema revision, FK consistency, key row counts and publication/audit integrity; decrypt a controlled synthetic MFA fixture and render a synthetic report to validate dependent keys/fonts. Measure actual recovery time. Invalidate restored sessions and one-time activation/reset proofs through the recovery procedure so old credentials do not regain validity. Record the drill, failures and corrective action; backup creation alone is not recoverability evidence.

Stage 8B supplies the [deployment and backup pipeline](docs/STAGE_8B_DEPLOYMENT.md), with Nginx-only host ports, an internal database network, distinct runtime/migration/backup authentication, and gzip backup/restore tooling. This does not establish target-host acceptance or authorize a live rollout.

## 11. Migration, implementation and coding contract

**Migration status:** The architecture-only increment changed documentation; Stage 1 supplied foundation and role scripts. Stage 2 supplies reviewed initial revision `0001` for 26 requested/supporting tables; Stage 3A adds `0002` for server sessions and related guards. Both have actual PostgreSQL tests. It does not migrate the whole target ERD. [Stage 2 scope and rollback](docs/STAGE_2_MODELS.md) lists deferred tables and policies, structural enforcement, and refusal to downgrade populated schemas. No production database has been migrated.

Future implementation follows the existing playbook and stops at each acceptance gate:

| Gate | Required work and evidence | Scope discipline |
|---|---|---|
| G0 | Resolve/record scope, school/demo policy, permissions, schema and ethics decisions | This architecture is submitted for review, not G0 approval |
| G1 | Factory/config, PostgreSQL/migrations, identity/session/MFA, deny-default policy, atomic audit and actual privilege tests | No student-data features exposed before identity/policy tests pass |
| G2 | Academic structure, profiles, verified links, enrollment/transfer and assignments | Real concurrent capacity tests, dated integrity and access checks |
| G3 | Calendar, timetable and attendance | Cross-term collision, roster/date/window/correction evidence |
| G4 | Frozen grading, review, immutable publication/revision, individual PDF, annual progression | School-approved or explicitly synthetic examples; Khmer visual check |
| G5 | Five role dashboards, portals, scoped exports and localization | Wrong-role/object tests for every read/download; P1 only if approved |
| G6 | Integration, security regression, performance/UAT and evidence | No unresolved critical/high defect; honest not-executed results |
| G7 | Clean reproducible demo build, TLS/private DB, migration/backup separation and restore | Deployment only when explicitly authorized; live use separately approved |

For every later schema increment, review FK/cardinality/retention effects; generate and inspect Alembic upgrade/downgrade scripts; test a clean database and an upgrade from the prior revision on PostgreSQL. Include the role grants and immutable-state protections in migration verification. Backfill with validated synthetic test cases before any authorized live use. Do not let a downgrade drop published history: document a forward repair or controlled restore when rollback would destroy records. Never run `create_all()` or auto-migrate on web worker startup as a substitute for migration history.

Coding invariants for all future work:

1. Thin routes and substantial services: domain formulas, conflicts and transactions belong in `app/services/`, reusable pure arithmetic in `rules.py`.
2. SQLAlchemy parameterized queries only for user data; no SQL interpolation. Reviewed DDL/privilege SQL is migration/operator code with fixed identifiers, not request-derived text.
3. Validate server-side, escape output, apply CSRF and scope every query/object/download/mutation; UI hiding is never authorization.
4. Keep accounts distinct from profiles, role assignments explicit, MFA secrets encrypted and all credentials out of exports/audit.
5. Use Decimal and explicit precision/rounding; UTC event timestamps and Phnom Penh business dates with half-open eligibility.
6. Never hard-delete users/academic records, silently alter frozen policy or overwrite issued history; revisions retain provenance.
7. Domain and mutation audit commit together. Use tested locks, database constraints, optimistic versions and idempotency for concurrent/repeated actions.
8. Add no unapproved module, major dependency, permission expansion, actual child data, automatic commit or live deployment.
9. Update requirement/test traceability and evidence with actual results for the requested increment, then stop at its review gate.

## 12. Requirement traceability and acceptance plan

This section maps the architecture; it does not mark a requirement implemented or an acceptance test passed. `AT-xx` maps one-to-one to `FR-xx` in the existing [test register](docs/09_DEVELOPMENT_TESTING.md). Ranges below include every number in the range.

### 12.1 Functional coverage

| Requirements | Architecture contract | Required acceptance evidence |
|---|---|---|
| FR-01, FR-02, FR-03, FR-04, FR-05, FR-06 | Sections 5–8, 10: accounts, phases, MFA, role/object access, audit and reset | AT-01–AT-06; SEC-01–SEC-06; audit rollback and last-admin/token races |
| FR-07, FR-08, FR-09 | Sections 2, 7–8: years/terms, curricula, rooms/sections | AT-07–AT-09; bounds, uniqueness, active/current and frozen-state checks |
| FR-10, FR-11, FR-12, FR-13, FR-14 | Sections 6–8: separate profiles, guardian authority, dated placements and assignments | AT-10–AT-14; concurrent last seat, overlapping placement, transfer rollback, revoked link |
| FR-15 | Sections 7–8: explicit annual progression and destination placement | AT-15; approved annual evidence, duplicate prevention, graduation/history |
| FR-16, FR-17, FR-18 | Sections 7–8: calendar and recurring schedule | AT-16–AT-18; resource races, adjacent intervals, cross-term dates and own teacher scope |
| FR-19, FR-20, FR-21, FR-22 | Sections 7–8: actual attendance sessions, window, corrections and denominator | AT-19–AT-22; unmarked versus absent, boundary times, cancelled/future/foreign slots |
| FR-23, FR-24, FR-25, FR-26 | Sections 7–8: frozen policy, score state/eligibility, review and Decimal results | AT-23–AT-26; approved worked examples, zero/missing, weights/maxima, ties/stale saves |
| FR-27, FR-28, FR-29 | Sections 7–9: immutable publication, corrections and bilingual report | AT-27–AT-29; atomic full-cohort revisions, source changes, unauthorized downloads, Khmer PDF |
| FR-30, FR-31, FR-32, FR-33, FR-34, FR-35 | Sections 6, 9: role dashboards, self/linked portals, exports and locale | AT-30–AT-35; scoped counts, no draft leak, CSV formula safety, mobile/Khmer review |
| FR-36, FR-37, FR-38, FR-39, FR-40 | Sections 2, 6–9: conditional import, leave, notices, batch PDF and short courses | AT-36–AT-40 only when separately approved; verify P0 behavior is preserved |
| FR-41 | Sections 3, 10–11: reproducible private deployment and restore | AT-41; actual restricted roles, TLS/network inspection, clean restore |
| FR-42 | Sections 11–12: integrated verification and evaluation | AT-42; complete expected/actual evidence, review and no critical/high defect |

### 12.2 Nonfunctional coverage

| Requirement | Architecture control | Required verification |
|---|---|---|
| NFR-01 | Server sessions, password hashing, admin MFA, expiry/revocation | Fixation, idle/absolute limits, replay, throttle, pending route and recovery tests |
| NFR-02 | Default deny plus route/object/field/state policy | Full five-role negative matrix, unrelated student/teacher/guardian IDs and direct PDFs/POSTs |
| NFR-03 | CSRF, input bounds, ORM parameters, escaping/CSP, safe redirects/CSV/PDF fetching | Missing/bad token, XSS-like input, malformed dates/numbers, hostile redirects/files/URLs |
| NFR-04 | Minimal profiles, verified current guardian authority, private outputs | Data/log/export review, link revocation, approved retention; no actual child data in dev |
| NFR-05 | Atomic audit, restricted DB grants, immutable snapshots | Forced audit failure, real runtime UPDATE/DELETE/TRUNCATE denial, secret exclusion and historical revision checks |
| NFR-06 | Consistent PostgreSQL locks, constraints and versions | Two-connection races for seats, overlaps, assignment, last admin, score/save and publish/correct |
| NFR-07 | UTF-8, local Khmer fonts, locale and business dates | Database/CSV round-trip, browser/PDF shaping and native-reader review |
| NFR-08 | Semantic forms, focus/keyboard/touch layout | 360px/mobile and desktop, 200% zoom, contrast and accessible status/error checks |
| NFR-09 | Scoped pagination/indexes and bounded reports | Proposed 1,000 students, 50 teachers, 30 sections, 20 concurrent sessions; measure common-read p95 against proposed ≤2s target |
| NFR-10 | Encrypted off-host backup, keys and isolated restore | Actual restore integrity and elapsed time versus proposed RPO 24h/RTO 4h; no fabricated recovery claim |
| NFR-11 | Modular services, tested exact pins, migrations and documentation | Clean environment install/migrate/run, dependency/secret review and CI with PostgreSQL |
| NFR-12 | Transaction boundaries, optimistic concurrency and idempotency | Failure injection, stale form, repeated submit, safe 409/500 behavior and no partial result |
| NFR-13 | Non-root app, TLS proxy, private database and separate credentials | Container/user/network/port/trusted-header checks, debug off and actual grants |
| NFR-14 | Per-increment unit/integration/request/E2E tests and traceability | All P0 acceptance evidence, no high/critical defect; proposed ≥80% critical-module branch coverage is supporting evidence only |
| NFR-15 | School/university approval and synthetic/minimized evaluation records | Authorized participants/consent and honest evaluation findings; research data kept separate |

### 12.3 Test design and boundaries

Use synthetic accounts for all five roles, unrelated students/teachers/guardians, revoked/unverified links and profiles without accounts. Fix the clock for UTC/local-midnight, expiry and edit-window boundaries. Use two independent PostgreSQL connections and synchronization barriers for concurrency; do not simulate a database race with a single session.

Success cases must have corresponding invalid, unauthorized, stale, boundary and rollback cases. In particular: 0 and maximum score; invalid negative/over-maximum/NaN; missing versus recorded zero; 49.995/89.995 rounding; adjacent and short intersecting recurrence windows without a matching weekday; capacity at transfer date; exact 20-minute/8-hour/300-second expiry; 48-hour demo attendance limit; pending MFA route access; cross-object PDF/CSV; source edits while publishing; rejected correction leaves current results unchanged; failed audit leaves no domain mutation; successful correction preserves prior snapshots and revises all affected ranks.

Core planned commands, **not executed by this documentation change**, are `python -m pytest -q` for the implemented suite, targeted PostgreSQL integration invocations against an isolated test DB, and `flask --app app:create_app db upgrade` for reviewed migrations in that isolated environment once those migrations exist. Their presence here does not imply currently missing tests or migration configuration can run. Each future result records exact command, interpreter/dependency/DB versions, fixture scope, expected/actual, timestamp, reviewer and artifact. Do not substitute the prior starter test count for new evidence.

Manual acceptance remains necessary for Khmer/English translations and PDF shaping, mobile attendance/portal flows, school-approved grading/report specimens, the permission matrix, correction reviewer separation, restoration and real hosting configuration. Performance, accessibility, NIST alignment and production-readiness claims require measured/reviewed evidence appropriate to each claim.

## 13. Historical architecture-only verification and review gate

This section preserves evidence from the original architecture-only increment, when only this file changed. Current Stage 1 implementation and test evidence is recorded separately in [STAGE_1_FOUNDATION.md](docs/STAGE_1_FOUNDATION.md). The historical documentation verification checked local links, complete FR/NFR/decision references, balanced Markdown fences, expected diagram types/entities, table structure and unchanged existing-file hashes. It does not prove Mermaid visual layout or complete deployed security.

| Verification | Status for this increment |
|---|---|
| Local links, traceability references and Markdown structure | Passed structural checks: 15 local links; all 42 FR, 15 NFR and 15 decision IDs present and valid; fences/table columns checked |
| Core ERD/table coverage and requested five-role/five-gate content | Passed structural checks: all 33 core dictionary models appear in ERDs; five roles and five gates present; 11 diagrams with recognized block types; content self-reviewed |
| Existing-file integrity / only ARCHITECTURE.md added | Passed SHA-256 comparison: all 27 pre-existing files unchanged; ARCHITECTURE.md is the only added repository file |
| Mermaid parse/render and diagram visual review | Not executed; Mermaid/CLI are not installed in the current environment; no dependency added for this task |
| Runtime application, PostgreSQL, migrations, MFA/authorization, PDF, mobile, concurrency and recovery | Not executed; no implementation changed |
| School/supervisor approval, official academic policy, production readiness | Not established; D-01–D-15 remain unresolved as applicable |

Commands executed on 03 December 2026: `python3 -` with inline standard-library document/link/identifier/table/ERD/hash assertions (22 checks passed); `node -` with `require.resolve` probes (Mermaid, Mermaid CLI and markdown-it unavailable); `git status --short` (failed because this folder is not a Git repository). These checks validate documentation scope and structure only; no application pytest, PostgreSQL or migration command was run.

The workspace has no Git repository metadata at the time of inspection; file hashes provide change-scope evidence instead of a Git diff. No repository initialization or commit is part of this task.

**Rules acknowledged:** preserve the repository's requirement IDs and approval gates; use the specified modular Flask/PostgreSQL architecture; enforce server-side deny-default access, CSRF and object scope; separate login identity from profiles; protect secrets and child data; preserve Decimal/time/history contracts; audit domain changes atomically; verify actual PostgreSQL and authorized-role behavior before acceptance; keep optional scope explicit; and never claim unrun tests, approved policy, a commit or a deployment. This prompt ends with the architecture available for review. It does not automatically start the next build prompt.
