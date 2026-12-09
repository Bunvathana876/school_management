# 06 | Product backlog
**Status:** proposed • all items initially Not started except starter domain spike (see doc 09)

**Stage 6C checkpoint (05 December 2026):** [Publication/report implementation and evidence](STAGE_6C_REPORTS.md) records revision 0010, user-approved initial publication snapshots, creator-bound fresh-auth confirmation, whole-term readiness and atomic locking, private individual/class ZIP downloads, and scoped student/guardian report lists. All reports remain Sample / Demonstration; short-course support is an offline template only. Full regression: 646 passed; final focused run: 81 passed, both zero skipped, with 46 publication/report cases and synthetic PDF/mobile evidence. Published corrections, official school approval, broader family portals and complete G4 remain pending. Earlier checkpoints are historical.

**Stage 6B checkpoint (04 December 2026):** [Grading implementation and evidence](STAGE_6B_GRADING.md) records revision 0009, user-approved versioned policy setup/freezing, common assessments, owned draft/submitted gradebooks, review/return, immutable submitted-score amendments and unpublished Decimal/cohort/rank previews. Full regression: 612 passed; final grading/migration/IDOR check: 85 passed, both zero skipped. The new module has 50 tests. Short-course support is a pure calculation helper only. Official policy approval, selected-policy replacement, approved/published revisions, reports, portals and complete G4 remain pending. Earlier checkpoints are historical.

**Stage 6A checkpoint (04 December 2026):** [Attendance implementation and evidence](STAGE_6A_ATTENDANCE.md) records revision 0008, own-teacher weekly/mobile rosters, explicit unmarked draft/reviewed submission, scheduled-end deadline checks, creator-bound fresh-auth academic amendments and scoped finalized Decimal rates. The user retained architecture rules and required an existing compatible frozen policy; no policy setup/freezing or role expansion was added. Full PostgreSQL regression: **563 passed, zero skipped**; 45 new attendance cases plus synthetic desktop/mobile evidence. Holiday/calendar integration, expired incomplete-draft recovery, publication revisions, policy/school acceptance and complete G3 remain pending. Earlier checkpoints are historical.

**Stage 5C checkpoint (04 December 2026):** [Timetable implementation and evidence](STAGE_5C_TIMETABLE.md) records revision 0007, global actual-occurrence teacher/room/class conflicts, live feedback, future revisions/ending, and audited academic-admin class/teacher print/CSV views. FR-17 has automated PostgreSQL and synthetic browser evidence; FR-14 has explicit dated assignment creation/listing only. Existing role separation and history rules remain in force. Calendar/cancellation (FR-16), teacher portal (FR-18), broader assignment lifecycle and full G2/G3 remain pending; this requested increment does not approve school calendar policy. Earlier checkpoints are historical.

**Stage 5B checkpoint (03 December 2026):** the user explicitly authorized CSV onboarding and selected independent profiles/non-secret summaries with every row valid. Migration 0006 and [CSV verification evidence](STAGE_5B_CSV_IMPORT.md) cover FR-36, pending guardian import and existing identity/enrollment boundaries. UTF-8 BOM, bounded creator-owned previews, commit revalidation, capacity/duplicate races, atomic audit and expiry cleanup are implemented. Full G1/G2, native-reader review and other P1 modules remain pending. Earlier checkpoints are historical.

**Stage 5A checkpoint (03 December 2026):** academic-admin setup, minimal independent profile registration, K–12 classes/dated enrollment/transfers and verified guardian authority are implemented. Revision 0005 and [407-test/browser evidence](STAGE_5A_ACADEMIC_SETUP.md) cover FR-07–13 and retained FR-03–05 boundaries. Super admins remain identity/security only. The user selected K–12 plus short-course calendars and deferred course enrollment. Full profile editing, withdrawal/progression, teaching assignments, academic-policy approval and full G2 remain pending. Earlier checkpoints are historical.

**Stage 4 checkpoint (03 December 2026):** super-admin account search/provisioning, soft deactivation/reactivation, role changes, controlled one-use password reset, action-bound step-up confirmation and redacted read-only audit are implemented. Revision 0004 and [verification evidence](STAGE_4_SUPER_ADMIN.md) cover the FR-01–06 identity slice and FR-30 security home. The prior identity/security-only decision excludes global academic thresholds and term controls. School verification/delivery policy, lost-authenticator recovery, localized UX and complete G1 remain open. Earlier checkpoints describe their historical scope.

**Stage 3B checkpoint (03 December 2026):** authentication/MFA routes, encrypted secrets with external versioned keys, shared throttling, session rotation/revocation, action-bound step-up and five role landing pages are implemented. Revision 0003 and [observed verification/setup](STAGE_3B_AUTHENTICATION.md) cover FR-02–05 and relevant NFRs. Recovery/account administration, academic dashboards and complete G1 remain outside this increment. Earlier checkpoints below describe their historical scope.

Story point estimates are relative complexity (1, 2, 3, 5, 8, 13), not hours, and are not validated velocity. One story maps to each functional requirement with test ID `AT-xx`. Split any 8/13-point story before committing. No automatic sprint commitment; capacity and review dates must be agreed. P0 protects the MVP; P1 is conditional; P2 deferred.

## Sprint 1 — discovery and design backlog
| Story | Owner | Deliverable / acceptance | Estimate |
|---|---|---|---:|
| DISC-01 | Student | Confirm deadline, supervisor expectations, approved research access and team capacity; charter reviewed | 3 |
| DISC-02 | Student + school | Interview roles, collect anonymized workflow and school policy examples; unresolved rules registered | 5 |
| DISC-03 | Student | SRS, process models, ERD and permission matrix reviewed with traceability | 5 |
| DISC-04 | Student | Role wireframes and Khmer PDF rendering spike with synthetic text; feedback recorded | 3 |
| DISC-05 | Student | Threat model, evaluation plan, sample dataset plan and baseline approvals; G0 recorded | 5 |

## Implementation stories
Each story includes role, benefit, acceptance tests, dependencies and proposed size. For every story also apply the shared Definition of Done in `AGENTS.md`.


### Sprint 2 — Identity, security and auditing

#### US-01 · P0 · 5 points — Provision or disable login accounts independently of school profiles; create unique login identifiers and securely deliver one-time activation credentials.
As **Super admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** New account has an allowed role and unique login; inactive account cannot authenticate; student profile can exist without an account; no credentials in audit/export; last active super admin protected.

**Traceability:** FR-01; test `AT-01`. Dependencies: G0. Owner: thesis developer (review by role representative). Status: Not started.

#### US-02 · P0 · 5 points — Authenticate and sign out using a password and appropriate role; force first-login password replacement.
As **All roles**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Valid credentials start pending authentication; invalid credentials give generic response with throttling; first-login change is required; logout invalidates server-side session; session ID rotates.

**Traceability:** FR-02; test `AT-02`. Dependencies: FR-01. Owner: thesis developer (review by role representative). Status: Not started.

#### US-03 · P0 · 5 points — Enroll and verify TOTP MFA and reauthenticate for sensitive actions.
As **Administrators**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Admin cannot reach protected resources without MFA; enrollment verifies first TOTP; recovery is controlled; step-up expires after five minutes; pending action is reconfirmed and reauthorized.

**Traceability:** FR-03; test `AT-03`. Dependencies: FR-02. Owner: thesis developer (review by role representative). Status: Not started.

#### US-04 · P0 · 5 points — Access only permitted pages, records and operations based on active role, relationship and resource state.
As **All roles**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Default deny on an undeclared endpoint; a teacher from another section, unrelated parent and other student cannot view or mutate target data; all downloads apply same policy; CSRF failure blocks unsafe methods.

**Traceability:** FR-04; test `AT-04`. Dependencies: FR-02. Owner: thesis developer (review by role representative). Status: Not started.

#### US-05 · P0 · 5 points — Review redacted and append-only audit records for domain changes and security events.
As **Super admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Authorized mutation and audit entry commit together or roll back; audit viewer is paginated and read-only; runtime role cannot update/delete audit; passwords, raw tokens and MFA secrets are excluded.

**Traceability:** FR-05; test `AT-05`. Dependencies: FR-04. Owner: thesis developer (review by role representative). Status: Not started.

#### US-06 · P0 · 3 points — Reset a forgotten password and revoke existing sessions under controlled administration.
As **Super admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Identity is verified by school procedure; temporary credential expires and is single-use; old session is invalidated; role change/deactivation revokes sessions; reason is recorded without the credential.

**Traceability:** FR-06; test `AT-06`. Dependencies: FR-01,FR-02,FR-05. Owner: thesis developer (review by role representative). Status: Not started.


### Sprint 3 — Academic setup and student lifecycle

#### US-07 · P0 · 3 points — Create academic years and K–12 terms with valid date ranges and statuses.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Start ≤ end; term is within year; overlap of K–12 semesters is rejected; only one year is marked current; locked/archived records cannot be silently edited.

**Traceability:** FR-07; test `AT-07`. Dependencies: FR-04,FR-05. Owner: thesis developer (review by role representative). Status: Not started.

#### US-08 · P0 · 5 points — Manage grade levels, curriculum tracks and grade-specific subject offerings.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Grade/stream codes and subject codes are unique; curriculum offerings reference valid grade and subject; historical offerings are preserved; published configurations cannot be edited retroactively.

**Traceability:** FR-08; test `AT-08`. Dependencies: FR-07. Owner: thesis developer (review by role representative). Status: Not started.

#### US-09 · P0 · 3 points — Manage classrooms and sections for each term with capacity, grade, curriculum and homeroom teacher.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Section code unique within term; valid teacher/room; capacity positive; effective capacity uses lower room and section limits; no hard deletion of referenced records.

**Traceability:** FR-09; test `AT-09`. Dependencies: FR-07,FR-08. Owner: thesis developer (review by role representative). Status: Not started.

#### US-10 · P0 · 5 points — Register and maintain student profiles and stable student codes independently from login credentials.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Duplicate code rejected; Khmer name is stored losslessly; English name is optional unless school requires it; minimum necessary fields validated; student status history retained.

**Traceability:** FR-10; test `AT-10`. Dependencies: FR-04,FR-05. Owner: thesis developer (review by role representative). Status: Not started.

#### US-11 · P0 · 5 points — Maintain teacher and guardian profiles and verify guardian relationships.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Role/profile links are compatible; a guardian may have multiple students and vice versa; duplicate active link rejected; revoked link immediately removes portal access; verification is recorded.

**Traceability:** FR-11; test `AT-11`. Dependencies: FR-01,FR-10. Owner: thesis developer (review by role representative). Status: Not started.

#### US-12 · P0 · 5 points — Enroll students into appropriate sections without overbooking or duplicate overlapping K–12 placements.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Eligibility and curriculum match; capacity and date overlap validated inside transaction; simultaneous last-seat requests cannot both succeed; historical enrollments retained.

**Traceability:** FR-12; test `AT-12`. Dependencies: FR-09,FR-10. Owner: thesis developer (review by role representative). Status: Not started.

#### US-13 · P0 · 5 points — Transfer, withdraw or complete enrollment while preserving attendance, score and history.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Transfer atomically ends old segment and starts new at effective date; same curriculum only in MVP; invalid effective date fails; source history remains queryable; withdrawal requires reason.

**Traceability:** FR-13; test `AT-13`. Dependencies: FR-12. Owner: thesis developer (review by role representative). Status: Not started.

#### US-14 · P0 · 3 points — Assign teachers to section-subjects with effective dates and assignment status.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Only active teacher and matching curriculum subject; effective dates within term; overlapping primary assignments for a section-subject rejected; historical assignment persists.

**Traceability:** FR-14; test `AT-14`. Dependencies: FR-08,FR-09,FR-11. Owner: thesis developer (review by role representative). Status: Partial: explicit future assignment creation/listing implemented in Stage 5C; broader lifecycle and review pending.


### Sprint 4 — Calendar, timetable and attendance

#### US-16 · P0 · 3 points — Manage school calendar including school-wide holidays, exam events and class cancellations.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Date and affected scope are explicit; cancelled sessions are not counted; change to already finalized attendance requires audited correction; events appear on applicable schedules.

**Traceability:** FR-16; test `AT-16`. Dependencies: FR-07,FR-09. Owner: thesis developer (review by role representative). Status: Not started.

#### US-17 · P0 · 8 points — Create, edit and view recurring weekly timetable slots, with teacher, room and section conflict detection.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Valid time/date/weekday and assignment; overlaps across terms on dates where both slots actually occur rejected; adjacent intervals accepted; concurrent conflict test passes.

**Traceability:** FR-17; test `AT-17`. Dependencies: FR-09,FR-14,FR-16. Owner: thesis developer (review by role representative). Status: Technical timetable increment implemented; human acceptance and calendar integration pending. See [Stage 5C evidence](STAGE_5C_TIMETABLE.md).

#### US-18 · P0 · 3 points — View own current teaching assignments, weekly timetable and dated class sessions.
As **Teacher**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Only assigned slots appear; today uses school time zone; holidays and cancellations labeled; own schedule not other teacher's private data.

**Traceability:** FR-18; test `AT-18`. Dependencies: FR-17,FR-04. Owner: thesis developer (review by role representative). Status: Own weekly/today teaching view implemented; calendar integration and human acceptance pending. See [Stage 6A evidence](STAGE_6A_ATTENDANCE.md).

#### US-19 · P0 · 5 points — Open actual attendance session and save attendance for eligible enrolled students.
As **Teacher**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Session unique by slot/date; roster determined by effective enrollment date; unmarked is not present; explicit mark-all-present action is reviewable; duplicate record rejected.

**Traceability:** FR-19; test `AT-19`. Dependencies: FR-12,FR-16,FR-17. Owner: thesis developer (review by role representative). Status: Dated unmarked roster, explicit held/bulk actions and atomic draft implemented; calendar integration and human acceptance pending. See [Stage 6A evidence](STAGE_6A_ATTENDANCE.md).

#### US-20 · P0 · 5 points — Submit completed attendance and edit only within approved edit window.
As **Teacher**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Draft missing marks not counted as absent; submission requires complete marks; finalized/expired session rejects normal edit; future, cancelled and out-of-assignment dates rejected.

**Traceability:** FR-20; test `AT-20`. Dependencies: FR-19. Owner: thesis developer (review by role representative). Status: Reviewed complete submission and frozen-policy scheduled-end deadline implemented; school-policy acceptance pending. See [Stage 6A evidence](STAGE_6A_ATTENDANCE.md).

#### US-21 · P0 · 3 points — Correct locked attendance with permission, fresh authentication and mandatory reason.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Reason and before/after recorded in same transaction; unauthorized teacher override denied; no correction on cancelled session without reopening procedure.

**Traceability:** FR-21; test `AT-21`. Dependencies: FR-03,FR-05,FR-20. Owner: thesis developer (review by role representative). Status: Fresh-auth staged amendment of finalized expired/locked sessions in open terms implemented; publication revisions and independent review remain deferred. See [Stage 6A evidence](STAGE_6A_ATTENDANCE.md).

#### US-22 · P0 · 3 points — View accurate attendance summaries scoped to a student, subject or section.
As **All authorized roles**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Denominator includes only eligible finalized held sessions; late counts present under proposed policy; excused treatment configurable; zero denominator displays N/A; drafts/cancellations excluded.

**Traceability:** FR-22; test `AT-22`. Dependencies: FR-20,FR-21. Owner: thesis developer (review by role representative). Status: Scoped finalized count-based Decimal summaries implemented; calendar integration, policy acceptance and portal presentation remain pending. See [Stage 6A evidence](STAGE_6A_ATTENDANCE.md).


### Sprint 5 — Assessment, grading, publication and reporting

#### US-15 · P0 · 5 points — Review annual progression and create next-year enrollment for promoted or repeating students.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Only authorized review of complete approved annual evidence; explicit promotion/repeat/graduation/withdrawal decision; no silent automatic advancement; rerun cannot duplicate next enrollment.

**Traceability:** FR-15; test `AT-15`. Dependencies: FR-13,FR-27,FR-07. Owner: thesis developer (review by role representative). Status: Not started.

#### US-23 · P0 · 5 points — Define, validate and freeze grading policy and assessment definitions for a term/curriculum subject.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Weights sum to exactly 100%; positive max score and coefficients; configured letter thresholds ordered; policy version linked to term; locked versions immutable.

**Traceability:** FR-23; test `AT-23`. Dependencies: FR-08,FR-14. Owner: thesis developer (review by role representative). Status: Stage 6B demonstration policy/assessment configuration and exact-version fresh-auth freeze implemented; official school policy and replacement workflow pending. See [Stage 6B evidence](STAGE_6B_GRADING.md).

#### US-24 · P0 · 5 points — Enter, validate and save score drafts for eligible students in assigned assessments.
As **Teacher**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Range 0..max; absent/missing/exempt state not conflated with zero; student eligibility on assessment date; optimistic version prevents overwrite; unassigned teacher denied.

**Traceability:** FR-24; test `AT-24`. Dependencies: FR-14,FR-23,FR-12. Owner: thesis developer (review by role representative). Status: Stage 6B dated teacher score drafts, strict Decimal validation, transfer provenance and concurrent/stale checks implemented; school acceptance pending. See [Stage 6B evidence](STAGE_6B_GRADING.md).

#### US-25 · P0 · 5 points — Submit gradebook for review; admin approves or returns with reason.
As **Teacher / Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Completeness checks before submit; submitted records read-only to teacher until returned; reviewer and reason tracked; approved gradebook cannot be silently edited.

**Traceability:** FR-25; test `AT-25`. Dependencies: FR-24,FR-05. Owner: thesis developer (review by role representative). Status: Stage 6B submit, approve/return submitted books and teacher reopen implemented; returning approved books deferred; human acceptance pending. See [Stage 6B evidence](STAGE_6B_GRADING.md).

#### US-26 · P0 · 8 points — Calculate normalized subject averages, weighted term results, letter grades and class ranks.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Use Decimal and approved policy; missing/unresolved score blocks result; competition rank tie rule documented; rounding follows versioned policy; matches school-validated examples.

**Traceability:** FR-26; test `AT-26`. Dependencies: FR-23,FR-25. Owner: thesis developer (review by role representative). Status: Stage 6B normalized frozen-policy Decimal previews, cohort eligibility and competition ranking implemented; school examples and publication acceptance pending. See [Stage 6B evidence](STAGE_6B_GRADING.md).

#### US-27 · P0 · 5 points — Publish approved term results and lock a completed term.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** All required gradebooks approved and data complete; publish creates immutable result snapshots; families see published only; locked term rejects normal changes; publication atomic.

**Traceability:** FR-27; test `AT-27`. Dependencies: FR-25,FR-26,FR-22. Owner: thesis developer (review by role representative). Status: Stage 6C implements initial demonstration whole-term publication: all books approved, complete term-end cohorts/scores/attendance, immutable staged snapshots, creator-bound step-up, stale-source checks, atomic pointer/lock/audit and idempotent concurrent confirmation. School-policy acceptance and published revisions remain pending. See [Stage 6C evidence](STAGE_6C_REPORTS.md).

#### US-28 · P0 · 5 points — Correct approved/published scores using a controlled revision workflow.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Fresh step-up and reason required; previous result retained; affected grades/ranks recomputed together; new revision replaces current only after approval/publication; audit links both.

**Traceability:** FR-28; test `AT-28`. Dependencies: FR-03,FR-27. Owner: thesis developer (review by role representative). Status: Partial Stage 6B: submitted/unpublished score amendments preserve originals with step-up/reason/audit. Approved/published result revisions deferred. See [Stage 6B evidence](STAGE_6B_GRADING.md).

#### US-29 · P0 · 5 points — Generate and download bilingual individual report card from published result snapshot.
As **Academic admin / Student / Parent**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** School-approved layout; correct Khmer shaping, names, attendance and scores; draft not accessible; authorized student/parent only; export audited; old revisions only admin as authorized.

**Traceability:** FR-29; test `AT-29`. Dependencies: FR-27,FR-04. Owner: thesis developer (review by role representative). Status: Stage 6C implements private K–12 sample PDF from immutable current snapshots, local regular/bold Noto Sans Khmer, isolated bounded no-network renderer, post-render access recheck and atomic download audit. Synthetic browser/PDF evidence exists; official specimen, native Khmer reader and historical revision downloads remain pending. See [Stage 6C evidence](STAGE_6C_REPORTS.md).


### Sprint 6 — Dashboards, family portals and localization

#### US-30 · P0 · 3 points — View relevant summary metrics and work queues.
As **Super admin / Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Counts scoped by current term and status; definitions documented; empty state explicit; audit events shown only to super admin; no individual student information on unauthorized dashboards.

**Traceability:** FR-30; test `AT-30`. Dependencies: FR-05,FR-12,FR-22,FR-27. Owner: thesis developer (review by role representative). Status: Not started.

#### US-31 · P0 · 3 points — View teacher dashboard with today's classes, pending attendance and grade submissions.
As **Teacher**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Only own assignments and tasks; actions link to authorized workflow; no stale counts after submission; responsive mobile design.

**Traceability:** FR-31; test `AT-31`. Dependencies: FR-18,FR-20,FR-25. Owner: thesis developer (review by role representative). Status: Own teacher schedule and gradebook navigation/status/entry implemented in Stages 6A/6B; full task metrics and dashboard acceptance pending. See [Stage 6B evidence](STAGE_6B_GRADING.md).

#### US-32 · P0 · 5 points — View own profile, schedule, attendance history and published academic results.
As **Student**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Student identity is derived from account link, not query string; draft results hidden; empty or graduated state supported; direct other-student URL denied.

**Traceability:** FR-32; test `AT-32`. Dependencies: FR-11,FR-22,FR-27,FR-29. Owner: thesis developer (review by role representative). Status: Stage 6C implements self-only current published report list/PDF from account-profile mapping, denying drafts and foreign IDs. Snapshot history survives profile archival while account authorization remains live. Broader attendance/schedule/progression portal remains pending. See [Stage 6C evidence](STAGE_6C_REPORTS.md).

#### US-33 · P0 · 5 points — Select linked child and view that child's schedule, attendance and published results.
As **Parent**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Child switcher lists verified active links only; tampered child ID denied; no active links yields safe empty state; revocation removes access without requiring new login.

**Traceability:** FR-33; test `AT-33`. Dependencies: FR-11,FR-32. Owner: thesis developer (review by role representative). Status: Stage 6C implements current reports only for verified unrevoked guardian links, scoped list and per-report download checks repeated after rendering. Revocation/account changes prevent release. Broader child dashboard/switcher/attendance/schedule portal remains pending. See [Stage 6C evidence](STAGE_6C_REPORTS.md).

#### US-34 · P0 · 3 points — Search and export scoped student/class attendance and approved result summaries.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Filter by term/section/status; consistent totals; server validates scope; spreadsheet formula injection neutralized in CSV; exported fields minimized and audit recorded.

**Traceability:** FR-34; test `AT-34`. Dependencies: FR-22,FR-27,FR-04. Owner: thesis developer (review by role representative). Status: Not started.

#### US-35 · P0 · 5 points — Use Khmer/English language switch, accessible forms and mobile-friendly navigation.
As **All roles**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** All core labels, errors, dates and report text reviewed in both languages; locale persists without changing permissions; no broken Khmer or clipped mobile forms.

**Traceability:** FR-35; test `AT-35`. Dependencies: FR-30,FR-31,FR-32,FR-33. Owner: thesis developer (review by role representative). Status: Stage 6C adds local Khmer font PDF templates with bilingual report fields and synthetic complex-script visual/mobile evidence. Native-reader terminology, perfect text extraction, application-wide translation/locale preference and accessibility acceptance remain pending. See [Stage 6C evidence](STAGE_6C_REPORTS.md).

#### US-36 · P1 · 5 points — Import students and teachers from UTF-8 CSV after preview and validation.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Accept BOM, limit file size/rows, validate duplicate and capacity both at preview and commit; all-or-nothing transaction; errors by row; no plaintext credentials in downloads.

**Traceability:** FR-36; test `AT-36`. Dependencies: FR-10,FR-11,FR-12,FR-05. Owner: thesis developer (review by role representative). Status: Technical increment implemented; review pending. See [Stage 5B evidence](STAGE_5B_CSV_IMPORT.md); guardian CSV extension remains pending authority until verified.

#### US-37 · P1 · 5 points — Request leave and review requests with reason and dates.
As **Parent / Student / Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Only linked child/self; overlapping request and invalid date rejected; approved leave is input to attendance confirmation, not automatic rewrite of locked records; decisions audited.

**Traceability:** FR-37; test `AT-37`. Dependencies: FR-11,FR-19,FR-21. Owner: thesis developer (review by role representative). Status: Not started.

#### US-38 · P1 · 3 points — Publish announcements for chosen roles, terms or sections and show unread notices.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Only intended recipient sees notice; publish/unpublish audited; no SMS, chat or email delivery; accessible list and empty state.

**Traceability:** FR-38; test `AT-38`. Dependencies: FR-04,FR-32,FR-33. Owner: thesis developer (review by role representative). Status: Not started.


### Sprint 7 — Verification and optional extensions

#### US-39 · P1 · 3 points — Export a bounded class batch of published report cards.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Each included student meets access policy and same term; size limits; private non-public temporary output; ZIP names safe; export audited.

**Traceability:** FR-39; test `AT-39`. Dependencies: FR-29. Owner: thesis developer (review by role representative). Status: User-requested Stage 6C class ZIP implemented with per-object current-publication authorization/audit, ID-only filenames, in-memory private no-store output and 30-report/32-MiB/60-second bounds. Individual download remains available for larger classes; merged PDF and load/school acceptance remain pending. See [Stage 6C evidence](STAGE_6C_REPORTS.md).

#### US-40 · P1 · 13 points — Configure short-course intakes, modular subjects and pass/fail results in separate program type.
As **Academic admin**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Concurrent short-course and K–12 enrollment allowed only by approved policy; no cross-program ranking; conflicts across overlapping intakes; intake certificate validated; no effect on P0 tests.

**Traceability:** FR-40; test `AT-40`. Dependencies: FR-07,FR-08,FR-12,FR-17,FR-27. Owner: thesis developer (review by role representative). Status: Catalog plus pure weighted-percentage/pass-fail calculator only; short-course intake/enrollment/grading schema and workflow remain deferred. See [Stage 6B evidence](STAGE_6B_GRADING.md).

#### US-42 · P0 · 8 points — Verify end-to-end workflows, authorization and usability with synthetic records and approved test users.
As **Thesis team / reviewer**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Traceable expected vs actual results; all release-blocking defects resolved; failed tests retained as evidence and retested; UAT feedback and limitations recorded.

**Traceability:** FR-42; test `AT-42`. Dependencies: FR-01..FR-35. Owner: thesis developer (review by role representative). Status: Not started.


### Sprint 8 — Deployment and recovery

#### US-41 · P0 · 8 points — Deploy reproducible private demo and perform database backup/restore.
As **IT operator**, I need this capability so that the related academic workflow is accurate, usable and access-controlled.

**Acceptance:** Pinned dependencies, migrations as separate role, runtime least privilege, no public DB port, HTTPS for remote deployment; restore into clean test DB and verify key counts and reports.

**Traceability:** FR-41; test `AT-41`. Dependencies: FR-05,FR-29,FR-35. Owner: thesis developer (review by role representative). Status: Not started.


## Priority and effort summary
| Sprint | P0 planned points | P1 conditional points | Gate |
|---|---:|---:|---|
| 1 | 21 | 0 | G0 requirements |

| 2 | 28 | 0 | G1 |
| 3 | 34 | 0 | G2 |
| 4 | 30 | 0 | G3 |
| 5 | 43 | 0 | G4 |
| 6 | 24 | 13 | G5 |
| 7 | 8 | 16 | G6 |
| 8 | 8 | 0 | G7 |

The relative points show a heavy workload in sprints 3 and 5. This is a first-pass backlog, not a promise that one person can finish it in 16 weeks. If measured velocity is lower, split or simplify P0 (e.g., controlled manual annual progression rather than a wizard; individual PDFs only; fewer dashboard metrics; single validated assessment policy) with supervisor approval; remove P1 before reducing security/integrity. Reserve final two weeks for defense and deployment rather than loading new features.

## Deferred items
P2-01 finance/payments; P2-02 LMS/library; P2-03 payroll/HR; P2-04 transport; P2-05 native app; P2-06 chat/SMS; P2-07 multi-school tenancy; P2-08 automatic schedule optimization; P2-09 AI analytics; P2-10 biometrics. No estimates until separately approved.
