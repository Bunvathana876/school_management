# 02 | Software Requirements Specification (SRS)
**Version 2.0 • Proposed baseline • English specification, bilingual product**

## 1. Purpose and intended audience
This SRS defines externally observable behavior for the thesis system. The original build prompts are inputs, not implementation authority. Primary audiences: supervisor, school sponsor, academic admin, teachers, thesis developer and reviewers. Detailed business rules are in document 03; architecture and data contracts in 04; backlog stories in 06. `FR-xx` and `NFR-xx` identifiers are stable; change via the decision register.

## 2. Product context and interfaces
Browser-based single-school academic administration. Five roles: `super_admin`, `academic_admin`, `teacher`, `student`, `parent`. The operator may be an authorized super admin/IT staff member but is not a sixth application role. Users log in through a web browser; outputs include HTML views, Khmer/English PDF and scoped CSV. PostgreSQL is internal, not a public service. A user may have no school profile if admin; profile records can exist without accounts. Each login has one role in MVP. External interfaces: browser HTTPS, authorized administrative CSV uploads/downloads, PDF generator with local static resources, backup operator CLI. No payment API, messaging provider, government API or native app. 

## 3. Functional requirements
Priority P0 = required; P1 = conditional after P0 gates; P2 = deferred. Acceptance checks are proposed tests, not passed results. Requirements must be validated with school representatives. Parent means a verified authorized guardian; not every biological parent necessarily has access.


### Identity and security

**FR-01 — Provision or disable login accounts independently of school profiles; create unique login identifiers and securely deliver one-time activation credentials.** (P0; actor: Super admin; planned sprint 2)

Acceptance criteria: New account has an allowed role and unique login; inactive account cannot authenticate; student profile can exist without an account; no credentials in audit/export; last active super admin protected.

Dependencies: G0. Verification: `AT-01`.

**FR-02 — Authenticate and sign out using a password and appropriate role; force first-login password replacement.** (P0; actor: All roles; planned sprint 2)

Acceptance criteria: Valid credentials start pending authentication; invalid credentials give generic response with throttling; first-login change is required; logout invalidates server-side session; session ID rotates.

Dependencies: FR-01. Verification: `AT-02`.

**FR-03 — Enroll and verify TOTP MFA and reauthenticate for sensitive actions.** (P0; actor: Administrators; planned sprint 2)

Acceptance criteria: Admin cannot reach protected resources without MFA; enrollment verifies first TOTP; recovery is controlled; step-up expires after five minutes; pending action is reconfirmed and reauthorized.

Dependencies: FR-02. Verification: `AT-03`.

**FR-04 — Access only permitted pages, records and operations based on active role, relationship and resource state.** (P0; actor: All roles; planned sprint 2)

Acceptance criteria: Default deny on an undeclared endpoint; a teacher from another section, unrelated parent and other student cannot view or mutate target data; all downloads apply same policy; CSRF failure blocks unsafe methods.

Dependencies: FR-02. Verification: `AT-04`.

**FR-05 — Review redacted and append-only audit records for domain changes and security events.** (P0; actor: Super admin; planned sprint 2)

Acceptance criteria: Authorized mutation and audit entry commit together or roll back; audit viewer is paginated and read-only; runtime role cannot update/delete audit; passwords, raw tokens and MFA secrets are excluded.

Dependencies: FR-04. Verification: `AT-05`.

**FR-06 — Reset a forgotten password and revoke existing sessions under controlled administration.** (P0; actor: Super admin; planned sprint 2)

Acceptance criteria: Identity is verified by school procedure; temporary credential expires and is single-use; old session is invalidated; role change/deactivation revokes sessions; reason is recorded without the credential.

Dependencies: FR-01,FR-02,FR-05. Verification: `AT-06`.


### Academic structure and lifecycle

**FR-07 — Create academic years and K–12 terms with valid date ranges and statuses.** (P0; actor: Academic admin; planned sprint 3)

Acceptance criteria: Start ≤ end; term is within year; overlap of K–12 semesters is rejected; only one year is marked current; locked/archived records cannot be silently edited.

Dependencies: FR-04,FR-05. Verification: `AT-07`.

**FR-08 — Manage grade levels, curriculum tracks and grade-specific subject offerings.** (P0; actor: Academic admin; planned sprint 3)

Acceptance criteria: Grade/stream codes and subject codes are unique; curriculum offerings reference valid grade and subject; historical offerings are preserved; published configurations cannot be edited retroactively.

Dependencies: FR-07. Verification: `AT-08`.

**FR-09 — Manage classrooms and sections for each term with capacity, grade, curriculum and homeroom teacher.** (P0; actor: Academic admin; planned sprint 3)

Acceptance criteria: Section code unique within term; valid teacher/room; capacity positive; effective capacity uses lower room and section limits; no hard deletion of referenced records.

Dependencies: FR-07,FR-08. Verification: `AT-09`.

**FR-10 — Register and maintain student profiles and stable student codes independently from login credentials.** (P0; actor: Academic admin; planned sprint 3)

Acceptance criteria: Duplicate code rejected; Khmer name is stored losslessly; English name is optional unless school requires it; minimum necessary fields validated; student status history retained.

Dependencies: FR-04,FR-05. Verification: `AT-10`.

**FR-11 — Maintain teacher and guardian profiles and verify guardian relationships.** (P0; actor: Academic admin; planned sprint 3)

Acceptance criteria: Role/profile links are compatible; a guardian may have multiple students and vice versa; duplicate active link rejected; revoked link immediately removes portal access; verification is recorded.

Dependencies: FR-01,FR-10. Verification: `AT-11`.

**FR-12 — Enroll students into appropriate sections without overbooking or duplicate overlapping K–12 placements.** (P0; actor: Academic admin; planned sprint 3)

Acceptance criteria: Eligibility and curriculum match; capacity and date overlap validated inside transaction; simultaneous last-seat requests cannot both succeed; historical enrollments retained.

Dependencies: FR-09,FR-10. Verification: `AT-12`.

**FR-13 — Transfer, withdraw or complete enrollment while preserving attendance, score and history.** (P0; actor: Academic admin; planned sprint 3)

Acceptance criteria: Transfer atomically ends old segment and starts new at effective date; same curriculum only in MVP; invalid effective date fails; source history remains queryable; withdrawal requires reason.

Dependencies: FR-12. Verification: `AT-13`.

**FR-14 — Assign teachers to section-subjects with effective dates and assignment status.** (P0; actor: Academic admin; planned sprint 3)

Acceptance criteria: Only active teacher and matching curriculum subject; effective dates within term; overlapping primary assignments for a section-subject rejected; historical assignment persists.

Dependencies: FR-08,FR-09,FR-11. Verification: `AT-14`.

**FR-15 — Review annual progression and create next-year enrollment for promoted or repeating students.** (P0; actor: Academic admin; planned sprint 5)

Acceptance criteria: Only authorized review of complete approved annual evidence; explicit promotion/repeat/graduation/withdrawal decision; no silent automatic advancement; rerun cannot duplicate next enrollment.

Dependencies: FR-13,FR-27,FR-07. Verification: `AT-15`.


### Calendar, timetable and attendance

**FR-16 — Manage school calendar including school-wide holidays, exam events and class cancellations.** (P0; actor: Academic admin; planned sprint 4)

Acceptance criteria: Date and affected scope are explicit; cancelled sessions are not counted; change to already finalized attendance requires audited correction; events appear on applicable schedules.

Dependencies: FR-07,FR-09. Verification: `AT-16`.

**FR-17 — Create, edit and view recurring weekly timetable slots, with teacher, room and section conflict detection.** (P0; actor: Academic admin; planned sprint 4)

Acceptance criteria: Valid time/date/weekday and assignment; overlaps across terms on dates where both slots actually occur rejected; adjacent intervals accepted; concurrent conflict test passes.

Dependencies: FR-09,FR-14,FR-16. Verification: `AT-17`.

**FR-18 — View own current teaching assignments, weekly timetable and dated class sessions.** (P0; actor: Teacher; planned sprint 4)

Acceptance criteria: Only assigned slots appear; today uses school time zone; holidays and cancellations labeled; own schedule not other teacher's private data.

Dependencies: FR-17,FR-04. Verification: `AT-18`.

**FR-19 — Open actual attendance session and save attendance for eligible enrolled students.** (P0; actor: Teacher; planned sprint 4)

Acceptance criteria: Session unique by slot/date; roster determined by effective enrollment date; unmarked is not present; explicit mark-all-present action is reviewable; duplicate record rejected.

Dependencies: FR-12,FR-16,FR-17. Verification: `AT-19`.

**FR-20 — Submit completed attendance and edit only within approved edit window.** (P0; actor: Teacher; planned sprint 4)

Acceptance criteria: Draft missing marks not counted as absent; submission requires complete marks; finalized/expired session rejects normal edit; future, cancelled and out-of-assignment dates rejected.

Dependencies: FR-19. Verification: `AT-20`.

**FR-21 — Correct locked attendance with permission, fresh authentication and mandatory reason.** (P0; actor: Academic admin; planned sprint 4)

Acceptance criteria: Reason and before/after recorded in same transaction; unauthorized teacher override denied; no correction on cancelled session without reopening procedure.

Dependencies: FR-03,FR-05,FR-20. Verification: `AT-21`.

**FR-22 — View accurate attendance summaries scoped to a student, subject or section.** (P0; actor: All authorized roles; planned sprint 4)

Acceptance criteria: Denominator includes only eligible finalized held sessions; late counts present under proposed policy; excused treatment configurable; zero denominator displays N/A; drafts/cancellations excluded.

Dependencies: FR-20,FR-21. Verification: `AT-22`.


### Assessment, grading and reporting

**FR-23 — Define, validate and freeze grading policy and assessment definitions for a term/curriculum subject.** (P0; actor: Academic admin; planned sprint 5)

Acceptance criteria: Weights sum to exactly 100%; positive max score and coefficients; configured letter thresholds ordered; policy version linked to term; locked versions immutable.

Dependencies: FR-08,FR-14. Verification: `AT-23`.

**FR-24 — Enter, validate and save score drafts for eligible students in assigned assessments.** (P0; actor: Teacher; planned sprint 5)

Acceptance criteria: Range 0..max; absent/missing/exempt state not conflated with zero; student eligibility on assessment date; optimistic version prevents overwrite; unassigned teacher denied.

Dependencies: FR-14,FR-23,FR-12. Verification: `AT-24`.

**FR-25 — Submit gradebook for review; admin approves or returns with reason.** (P0; actor: Teacher / Academic admin; planned sprint 5)

Acceptance criteria: Completeness checks before submit; submitted records read-only to teacher until returned; reviewer and reason tracked; approved gradebook cannot be silently edited.

Dependencies: FR-24,FR-05. Verification: `AT-25`.

**FR-26 — Calculate normalized subject averages, weighted term results, letter grades and class ranks.** (P0; actor: Academic admin; planned sprint 5)

Acceptance criteria: Use Decimal and approved policy; missing/unresolved score blocks result; competition rank tie rule documented; rounding follows versioned policy; matches school-validated examples.

Dependencies: FR-23,FR-25. Verification: `AT-26`.

**FR-27 — Publish approved term results and lock a completed term.** (P0; actor: Academic admin; planned sprint 5)

Acceptance criteria: All required gradebooks approved and data complete; publish creates immutable result snapshots; families see published only; locked term rejects normal changes; publication atomic.

Dependencies: FR-25,FR-26,FR-22. Verification: `AT-27`.

**FR-28 — Correct approved/published scores using a controlled revision workflow.** (P0; actor: Academic admin; planned sprint 5)

Acceptance criteria: Fresh step-up and reason required; previous result retained; affected grades/ranks recomputed together; new revision replaces current only after approval/publication; audit links both.

Dependencies: FR-03,FR-27. Verification: `AT-28`.

**FR-29 — Generate and download bilingual individual report card from published result snapshot.** (P0; actor: Academic admin / Student / Parent; planned sprint 5)

Acceptance criteria: School-approved layout; correct Khmer shaping, names, attendance and scores; draft not accessible; authorized student/parent only; export audited; old revisions only admin as authorized.

Dependencies: FR-27,FR-04. Verification: `AT-29`.


### Dashboards, family portals and extensions

**FR-30 — View relevant summary metrics and work queues.** (P0; actor: Super admin / Academic admin; planned sprint 6)

Acceptance criteria: Counts scoped by current term and status; definitions documented; empty state explicit; audit events shown only to super admin; no individual student information on unauthorized dashboards.

Dependencies: FR-05,FR-12,FR-22,FR-27. Verification: `AT-30`.

**FR-31 — View teacher dashboard with today's classes, pending attendance and grade submissions.** (P0; actor: Teacher; planned sprint 6)

Acceptance criteria: Only own assignments and tasks; actions link to authorized workflow; no stale counts after submission; responsive mobile design.

Dependencies: FR-18,FR-20,FR-25. Verification: `AT-31`.

**FR-32 — View own profile, schedule, attendance history and published academic results.** (P0; actor: Student; planned sprint 6)

Acceptance criteria: Student identity is derived from account link, not query string; draft results hidden; empty or graduated state supported; direct other-student URL denied.

Dependencies: FR-11,FR-22,FR-27,FR-29. Verification: `AT-32`.

**FR-33 — Select linked child and view that child's schedule, attendance and published results.** (P0; actor: Parent; planned sprint 6)

Acceptance criteria: Child switcher lists verified active links only; tampered child ID denied; no active links yields safe empty state; revocation removes access without requiring new login.

Dependencies: FR-11,FR-32. Verification: `AT-33`.

**FR-34 — Search and export scoped student/class attendance and approved result summaries.** (P0; actor: Academic admin; planned sprint 6)

Acceptance criteria: Filter by term/section/status; consistent totals; server validates scope; spreadsheet formula injection neutralized in CSV; exported fields minimized and audit recorded.

Dependencies: FR-22,FR-27,FR-04. Verification: `AT-34`.

**FR-35 — Use Khmer/English language switch, accessible forms and mobile-friendly navigation.** (P0; actor: All roles; planned sprint 6)

Acceptance criteria: All core labels, errors, dates and report text reviewed in both languages; locale persists without changing permissions; no broken Khmer or clipped mobile forms.

Dependencies: FR-30,FR-31,FR-32,FR-33. Verification: `AT-35`.

**FR-36 — Import students and teachers from UTF-8 CSV after preview and validation.** (P1; actor: Academic admin; planned sprint 6)

Acceptance criteria: Accept BOM, limit file size/rows, validate duplicate and capacity both at preview and commit; all-or-nothing transaction; errors by row; no plaintext credentials in downloads.

Dependencies: FR-10,FR-11,FR-12,FR-05. Verification: `AT-36`.

**FR-37 — Request leave and review requests with reason and dates.** (P1; actor: Parent / Student / Academic admin; planned sprint 6)

Acceptance criteria: Only linked child/self; overlapping request and invalid date rejected; approved leave is input to attendance confirmation, not automatic rewrite of locked records; decisions audited.

Dependencies: FR-11,FR-19,FR-21. Verification: `AT-37`.

**FR-38 — Publish announcements for chosen roles, terms or sections and show unread notices.** (P1; actor: Academic admin; planned sprint 6)

Acceptance criteria: Only intended recipient sees notice; publish/unpublish audited; no SMS, chat or email delivery; accessible list and empty state.

Dependencies: FR-04,FR-32,FR-33. Verification: `AT-38`.

**FR-39 — Export a bounded class batch of published report cards.** (P1; actor: Academic admin; planned sprint 7)

Acceptance criteria: Each included student meets access policy and same term; size limits; private non-public temporary output; ZIP names safe; export audited.

Dependencies: FR-29. Verification: `AT-39`.

**FR-40 — Configure short-course intakes, modular subjects and pass/fail results in separate program type.** (P1; actor: Academic admin; planned sprint 7)

Acceptance criteria: Concurrent short-course and K–12 enrollment allowed only by approved policy; no cross-program ranking; conflicts across overlapping intakes; intake certificate validated; no effect on P0 tests.

Dependencies: FR-07,FR-08,FR-12,FR-17,FR-27. Verification: `AT-40`.


### Deployment and verification

**FR-41 — Deploy reproducible private demo and perform database backup/restore.** (P0; actor: IT operator; planned sprint 8)

Acceptance criteria: Pinned dependencies, migrations as separate role, runtime least privilege, no public DB port, HTTPS for remote deployment; restore into clean test DB and verify key counts and reports.

Dependencies: FR-05,FR-29,FR-35. Verification: `AT-41`.

**FR-42 — Verify end-to-end workflows, authorization and usability with synthetic records and approved test users.** (P0; actor: Thesis team / reviewer; planned sprint 7)

Acceptance criteria: Traceable expected vs actual results; all release-blocking defects resolved; failed tests retained as evidence and retested; UAT feedback and limitations recorded.

Dependencies: FR-01..FR-35. Verification: `AT-42`.


## 4. Nonfunctional requirements

**NFR-01 — Security — password and session.** Use a memory-hard password hash, strong minimum length (proposed 15 characters for password-only), allow at least 64 characters, reject common passwords, rate-limit attempts, and use revocable server-side sessions. Rotate session ID on authentication/privilege change; enforce 20-minute idle and proposed 8-hour absolute limit. Require HTTPS and Secure/HttpOnly/SameSite cookies in deployed environment.

Verification: Tests for throttling, expiry, revocation, fixation, no plaintext credentials; protected route denied while pending MFA. Planned sprint(s): 2.

**NFR-02 — Authorization.** Deny by default; role plus object, scope, relationship and state rules enforced for query, route, export and mutation. Use 403 or 404 consistently without leaking object existence.

Verification: Negative matrix tests on every protected route, including cross-student PDF and POST mutation. Planned sprint(s): 2–7.

**NFR-03 — Request and input safety.** CSRF for all unsafe browser methods; parameterized ORM; server-side validation; escape template content; restrictive CSP; upload bounds; CSV formula safety; safe redirect allowlist.

Verification: Bad CSRF, SQL-like input, stored XSS, malformed dates, forged redirects and oversized CSV fail safely. Planned sprint(s): 2–7.

**NFR-04 — Privacy.** Minimize student data; separate identity/profiles; verify guardian relationships; no real student data in dev; no public media or academic exports; retention and correction policy approved by school.

Verification: Review data dictionary and test logs/exports; unauthorized links revoke access immediately; privacy checklist approved. Planned sprint(s): 1–8.

**NFR-05 — Audit and integrity.** Domain/audit writes atomic; audit append-only for runtime role, not tamper-proof against DB owner; redaction, reason, actor, timestamp and correlation ID; immutable published snapshots.

Verification: Rollback test, restricted DB role test, secret scan, historical snapshot tests. Planned sprint(s): 2–7.

**NFR-06 — Concurrency.** Database constraints plus consistent transaction lock order; capacity, enrollment, schedule, publication and updates race-safe.

Verification: Two concurrent connections attempt conflict; at most one valid result; no partial data. Planned sprint(s): 3–7.

**NFR-07 — Localization.** UTF-8 end-to-end, Unicode Khmer labels and names, human-reviewed Khmer and English, local date/time, embedded or available licensed Khmer font and complex-script rendering.

Verification: Round-trip Khmer text in DB, UI, CSV and PDF; native-reader visual check. Planned sprint(s): 1–7.

**NFR-08 — Accessibility and responsiveness.** Target WCAG 2.2 AA where feasible; keyboard operation, visible focus, semantic labels, readable contrast, 44px preferred touch targets, no color-only status, responsive at 360px and desktop.

Verification: Manual keyboard and contrast review plus automated checks; attendance and portal mobile test. Planned sprint(s): 4–7.

**NFR-09 — Performance.** Proposed synthetic test workload: 1,000 students, 50 teachers, 30 sections, 20 concurrent sessions; p95 common authenticated read response ≤2s in defined test environment; pagination and indexes.

Verification: Record hardware, dataset, workload, p50/p95, errors and results; no performance claim until tested. Planned sprint(s): 7.

**NFR-10 — Recoverability.** Daily encrypted backup to separate restricted location, 30-day proposed retention; proposed RPO 24h and RTO 4h. Restore exercise and integrity verification; document failure handling.

Verification: Restore into isolated DB; check users/records/snapshots with checksums/counts and measure elapsed time. Planned sprint(s): 8.

**NFR-11 — Maintainability.** Modular monolith, thin routes, typed domain services, repeatable migrations, pinned dependencies, environment config, docs and tests; no secrets in Git.

Verification: Clean checkout install, migrate and run tests; CI lint/test with PostgreSQL; dependency and secret checks. Planned sprint(s): 2–8.

**NFR-12 — Reliability.** Explicit transaction boundaries, no silent failures, idempotent important operations, optimistic locking for stale forms, safe error pages and useful server logs without PII.

Verification: Induced failure rolls back; stale write rejected; duplicate submissions do not duplicate records. Planned sprint(s): 2–7.

**NFR-13 — Deployment.** Non-root app container; reverse proxy TLS; database private network; separate migration/runtime/backup credentials; dev debug disabled, trusted proxy config restricted.

Verification: Review compose/proxy, check exposed ports, test actual role permissions, smoke test TLS and redirects. Planned sprint(s): 8.

**NFR-14 — Verification.** All P0 requirements have acceptance evidence; no open critical/high defects; unit/integration/E2E tests in every sprint; target ≥80% branch coverage in critical domain/security modules (coverage does not prove correctness).

Verification: Traceability matrix with status, test artifact, date and reviewer; exceptions documented, not hidden. Planned sprint(s): 1–8.

**NFR-15 — Ethics and evaluation.** Obtain university and school authorization before collecting participant or school data; informed consent as required; minimize identifiers and separate research notes from production data.

Verification: Document approvals, consent process, anonymized data storage and deletion plan; no fabricated findings. Planned sprint(s): 1–8.


## 5. Explicit exclusions and policy boundaries
P0 does not require finance, fee billing, online payments, payroll, library, transportation, LMS, chat, native mobile app, face recognition, multi-tenant school deployment, AI predictions or automatic timetable optimization. Short courses may be added only after K–12 meets core gates. No government or legal compliance claim is made. All academic thresholds and grade formulas are proposed/configurable and require school approval before official publication. School records are not automatically deleted; retention/deletion rules require separate approval and operator procedure.

## 6. Data and acceptance dependencies
Required school inputs: current calendar and academic year structure; approved grade/stream/subject list, maximum scores, weighting/coefficient examples, ranking and promotion rules; attendance policy and real report card specimen (anonymized); sample roles and guardian verification; authorized test users. See decision register. No real school rollout before authentication, MFA, session invalidation, permission checks, audit, restore and review gates. Traceability is available in 06 and 09.
