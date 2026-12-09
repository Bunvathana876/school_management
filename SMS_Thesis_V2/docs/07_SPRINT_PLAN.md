# 07 | Development roadmap and sprint planning
**Proposed 16-week schedule • Eight two-week sprints • confirm team capacity and deadline at G0.** Relative weeks, not calendar dates. Core-first, iterative vertical slices. Agile-inspired workflow for individual/small-team thesis; do not claim full Scrum team roles unless they actually exist.

**Stage 6C checkpoint (05 December 2026):** [Publication/report implementation and evidence](STAGE_6C_REPORTS.md) records revision 0010, user-approved initial publication snapshots, creator-bound fresh-auth confirmation, whole-term readiness and atomic locking, private individual/class ZIP downloads, and scoped student/guardian report lists. All reports remain Sample / Demonstration; short-course support is an offline template only. Full regression: 646 passed; final focused run: 81 passed, both zero skipped, with 46 publication/report cases and synthetic PDF/mobile evidence. Published corrections, official school approval, broader family portals and complete G4 remain pending. Earlier checkpoints are historical.

**Stage 6B checkpoint (04 December 2026):** [Grading implementation and evidence](STAGE_6B_GRADING.md) records revision 0009, user-approved versioned policy setup/freezing, common assessments, owned draft/submitted gradebooks, review/return, immutable submitted-score amendments and unpublished Decimal/cohort/rank previews. Full regression: 612 passed; final grading/migration/IDOR check: 85 passed, both zero skipped. The new module has 50 tests. Short-course support is a pure calculation helper only. Official policy approval, selected-policy replacement, approved/published revisions, reports, portals and complete G4 remain pending. Earlier checkpoints are historical.

**Stage 6A checkpoint (04 December 2026):** [Attendance implementation and evidence](STAGE_6A_ATTENDANCE.md) records revision 0008, own-teacher weekly/mobile rosters, explicit unmarked draft/reviewed submission, scheduled-end deadline checks, creator-bound fresh-auth academic amendments and scoped finalized Decimal rates. The user retained architecture rules and required an existing compatible frozen policy; no policy setup/freezing or role expansion was added. Full PostgreSQL regression: **563 passed, zero skipped**; 45 new attendance cases plus synthetic desktop/mobile evidence. Holiday/calendar integration, expired incomplete-draft recovery, publication revisions, policy/school acceptance and complete G3 remain pending. Earlier checkpoints are historical.

**Stage 5C checkpoint (04 December 2026):** [Timetable implementation and evidence](STAGE_5C_TIMETABLE.md) records revision 0007, global actual-occurrence teacher/room/class conflicts, live feedback, future revisions/ending, and audited academic-admin class/teacher print/CSV views. FR-17 has automated PostgreSQL and synthetic browser evidence; FR-14 has explicit dated assignment creation/listing only. Existing role separation and history rules remain in force. Calendar/cancellation (FR-16), teacher portal (FR-18), broader assignment lifecycle and full G2/G3 remain pending; this requested increment does not approve school calendar policy. Earlier checkpoints are historical.

**Stage 5B checkpoint (03 December 2026):** the user explicitly authorized CSV onboarding and selected independent profiles/non-secret summaries with every row valid. Migration 0006 and [CSV verification evidence](STAGE_5B_CSV_IMPORT.md) cover FR-36, pending guardian import and existing identity/enrollment boundaries. UTF-8 BOM, bounded creator-owned previews, commit revalidation, capacity/duplicate races, atomic audit and expiry cleanup are implemented. Full G1/G2, native-reader review and other P1 modules remain pending. Earlier checkpoints are historical.

**Stage 5A checkpoint (03 December 2026):** academic-admin setup, minimal independent profile registration, K–12 classes/dated enrollment/transfers and verified guardian authority are implemented. Revision 0005 and [407-test/browser evidence](STAGE_5A_ACADEMIC_SETUP.md) cover FR-07–13 and retained FR-03–05 boundaries. Super admins remain identity/security only. The user selected K–12 plus short-course calendars and deferred course enrollment. Full profile editing, withdrawal/progression, teaching assignments, academic-policy approval and full G2 remain pending. Earlier checkpoints are historical.

**Stage 4 checkpoint (03 December 2026):** super-admin account search/provisioning, soft deactivation/reactivation, role changes, controlled one-use password reset, action-bound step-up confirmation and redacted read-only audit are implemented. Revision 0004 and [verification evidence](STAGE_4_SUPER_ADMIN.md) cover the FR-01–06 identity slice and FR-30 security home. The prior identity/security-only decision excludes global academic thresholds and term controls. School verification/delivery policy, lost-authenticator recovery, localized UX and complete G1 remain open. Earlier checkpoints describe their historical scope.

**Stage 3B checkpoint (03 December 2026):** authentication/MFA routes, encrypted secrets with external versioned keys, shared throttling, session rotation/revocation, action-bound step-up and five role landing pages are implemented. Revision 0003 and [observed verification/setup](STAGE_3B_AUTHENTICATION.md) cover FR-02–05 and relevant NFRs. Recovery/account administration, academic dashboards and complete G1 remain outside this increment. Earlier checkpoints below describe their historical scope.

## 1. Roadmap at a glance
```mermaid
gantt
 title 16-week proposed roadmap (relative week 1 = 2027-01-04 example only)
 dateFormat YYYY-MM-DD
 axisFormat %d %b
 section Discover
 Requirements and design :a, 2027-01-04, 14d
 section Build
 Foundation and security :b, after a, 14d
 Academic records :c, after b, 14d
 Scheduling and attendance :d, after c, 14d
 Grading and reporting :e, after d, 14d
 Portals and dashboards :f, after e, 14d
 section Validate
 Testing and evaluation :g, after f, 14d
 Deployment and defense :h, after g, 14d
 Thesis writing (throughout) :i, 2027-01-04, 112d
```
The dates above are visualization placeholders, **not** your university schedule. Confirm actual start and defense date; use relative weeks in commitments.

| Sprint | Weeks | Goal | Key stories | Gate |
|---|---|---|---|---|
| 1 | 1–2 | Establish validated baseline | DISC-01–05 | G0 approved charter, SRS, school inputs and prototypes |
| 2 | 3–4 | Safe foundation | US-01–06 | G1 app, test DB, identity and audit; deny by default |
| 3 | 5–6 | Manage student records | US-07–14 | G2 register/enroll/transfer and guardian link |
| 4 | 7–8 | Operate school day | US-16–22 | G3 schedule collision and attendance workflow |
| 5 | 9–10 | Produce reliable academic results | US-15, US-23–29 | G4 validated grade approval, publish, PDF and progression |
| 6 | 11–12 | Complete role experiences | US-30–35; US-36–38 conditional | G5 portals, dashboard, localization; P1 cutoff |
| 7 | 13–14 | Evaluate and stabilize | US-42; US-39–40 only if surplus | G6 regression, UAT, thesis evidence |
| 8 | 15–16 | Release and defend | US-41 | G7 reproducible demo, restore, report and defense |

## 2. Detailed sprint plans
Each sprint has: first-day planning (choose capacity-limited stories and split large ones), short daily self-check, mid-sprint integration/QA, last two days demo and retrospective. Document test evidence as part of implementation. A failed gate blocks dependent release features; fix or replan instead of treating deadlines as proof of completion.

### Sprint 1 — Requirements and design
- Week 1: confirm university requirements, scope, thesis title, deadline, team, school access and consent; interview admin/teacher and guardian/student representatives only if approved; observe current workflow with anonymized materials; collect curriculum, grading, attendance and report requirements. Draft problem statement, objectives and source log. Resolve D-01–06 or log a blocker.
- Week 2: review SRS, use cases, ERD, permission matrix and risk register; demo all five role wireframes; test Khmer font shaping with synthetic report; draft research/evaluation instruments and prototype dataset; decide supported runtime/database; freeze G0 baseline and backlog priorities. Document exceptions and approval owners.
- Gate: supervisor accepts scope; school validates core rules or marks synthetic demo-only policy; research ethics decision recorded; schedule feasible. No application data model frozen until critical decisions reviewed.

### Sprint 2 — Foundation, identity and security
- Week 3: repo setup, environment validation, app factory, PostgreSQL dev/test service, migrations and fixtures; separate owner/runtime roles; identity models and safe admin provisioning; session state machine, CSRF and deny-default guard. Implement login/password change/logout and rate-limit tests.
- Week 4: admin MFA, controlled reset/recovery, step-up confirmation and session revocation; audit redaction and atomic writes; super-admin account/audit screens; authorization test matrix and CI. Conduct adversarial review of pending routes, stale sessions and last admin. Use no real data.
- Demo: active admin signs in, pending MFA blocked, teacher cannot open account management, deactivated session denied, audit redacted. Gate: automated security baseline and real PostgreSQL privilege tests pass.

### Sprint 3 — Academic and student lifecycle
- Week 5: academic year, term, curriculum/subject configuration, rooms/sections; enforce bounds, unique codes and state. Profiles independent of login; school-admin registration screens.
- Week 6: verified guardian links and revocation; enrollment capacity, dated segments, transfer/withdrawal and history; teaching assignment date rules; transaction locks and simultaneous capacity tests. Minimal search/pagination and audit. Record screenshot and synthetic workflow evidence.
- Demo: create class and student, enroll, link guardian, transfer with history; invalid capacity and wrong-curriculum transfers fail. Gate: referential integrity, access/ownership and rollback verified.

### Sprint 4 — Timetable and attendance
- Week 7: effective-dated timetable builder, calendar, recurring conflict engine and transaction locks; class/teacher views; test overlapping weekdays and dates across terms, adjacent intervals and concurrent collisions.
- Week 8: teacher today view, actual attendance sessions, roster eligibility, mobile marks and draft/submit, grace lock, admin corrections, summaries and cancellation rules; verify date boundaries and transfers. No default present. Record mobile screenshots and tests.
- Demo: reject three conflict types; teacher marks attendance, cannot mark future/cancelled/other teacher session, admin correction audited. Gate: authorized end-to-end schedule and attendance with denominator checks.

### Sprint 5 — Grading, publication and report
- Week 9: freeze validated policy; common assessment definitions; teacher gradebook, eligibility, missing states, score validation, versioned draft and submission/return/approval; Decimal service tests and reference examples.
- Week 10: normalized coefficients, result preview, rank and cohort, atomic immutable snapshots, publication/lock/correction; annual progression review; individual bilingual report from snapshot; verify Khmer PDF visually, compare manual calculation and transfer scenario.
- Demo: enter quiz/exam with distinct maxima, return/approve, preview blocked while incomplete, publish only after approved, produce Khmer/English report, correction revision retains prior snapshot. Gate: school-confirmed reference examples (or explicitly demo-only), correct permissions, audit and integrity.
- Capacity warning: heaviest sprint. Split publication and report into small stories; if needed shift low-risk dashboard work to later and simplify annual progression UI to a controlled form. Do not simplify calculation correctness or authorization.

### Sprint 6 — Portals, dashboard and polish
- Week 11: role-specific dashboards; student own and guardian linked portal (multi-child switch, schedule, finalized attendance, published results); scope report downloads, filter queries, basic CSV summary. Test revocation and arbitrary child/student IDs.
- Week 12: Khmer/English translation, responsive/keyboard review; accessible forms, errors, empty states; end-to-end integration and sample data. Implement P1 only if all P0 gates green and supervisor accepts scope (CSV import first, then leave/announcements if capacity). No P1 short-course build if core delayed.
- Gate: all five roles have usable workflows, no access leakage, bilingual core screens reviewed. Freeze new scope for final month.

### Sprint 7 — Quality assurance and evaluation
- Week 13: full regression with PostgreSQL, concurrency, security negative tests, dependency/secret scan, accessibility and performance workload; resolve critical/high defects; rerun tests, record actual evidence.
- Week 14: approved role-based user acceptance test with synthetic data; compare baseline timings and calculation examples; collect anonymous feedback; analyze limitations; restore rehearsal; finish diagrams and Chapter 5 draft. Optional bulk PDFs or short-course extension only if P0 accepted, evidence complete and real capacity remains; otherwise defer.
- Gate: pass acceptance register, no open high/critical issues, documented findings and limits. If a core requirement fails, fix/retest or clearly report limited prototype, not silently call complete.

### Sprint 8 — Deployment, thesis and defense
- Week 15: pinned Docker build, TLS proxy, private DB, migration/runtime privilege separation, backup/restore drill and smoke test in clean demo; document operator manual and setup. Use synthetic data; no public real-school pilot without further review.
- Week 16: finish thesis according to university format, references, appendices and test evidence; prepare defense slides, scripted demonstration and fallback screenshots; supervisor review; final version tag and archive. Reserve contingency for defects and writing. No new feature development.
- Gate: reproducible setup, restore measured, demonstration ready, limitations documented, supervisor acceptance.

## 3. Capacity and estimation
Story points in 06 are a relative proposal. Do not treat points as hours or promise 16-week completion. At kickoff calculate weekly available focused hours (team capacity × realistic availability), reserve 25% for testing/review/writing and 10–15% contingency; count only work actually available. Measure completed accepted stories after sprint 2, adjust velocity. Split 8+ point stories into thin vertical slices (service tests → route/form → integration). If too heavy, freeze P1, simplify dashboard/report breadth, controlled progression form, single school and one approved curriculum sample; ask supervisor to approve scope change. Never reduce baseline permission checks, audit integrity or safe data handling.

## 4. Sprint governance
- Board columns: Backlog, Ready, In progress, Review, Test, Done, Blocked. One story in progress per developer; issue includes ID, acceptance checks, dependency, estimate and reviewer. No story Done while tests unrun or acceptance unmet.
- Definition of Ready: requirement approved or explicitly demo-only; workflow and schema understood; acceptance tests defined; dependency available; feasible slice; security and data impact noted.
- Daily self-check: completed, today, blockers; identify scope changes and pending policy decisions. Weekly review with supervisor/representative (where available) and written log. Sprint demo uses synthetic users and exact acceptance scenarios. Retrospective: what worked, what failed, one measurable adjustment.
- Definition of Done: see `AGENTS.md`; code review, migration/test evidence, authorization, UI/localization, no secrets, docs and commit reviewed. Record actual test status; don't fabricate passing results.

## 5. Evidence and thesis writing by sprint
| Sprint | Thesis evidence |
|---|---|
| 1 | Interview protocol, approved requirements, research questions, chapter 1–3 draft |
| 2 | Architecture diagram, threat model, authentication test log |
| 3 | ERD revision, enrollment/transfer workflow and integrity tests |
| 4 | Conflict and attendance business rules, test results and mobile screens |
| 5 | Calculation examples, grade publication workflow, PDF specimen, snapshot tests |
| 6 | Role screenshots, accessibility/localization review, integration demo |
| 7 | UAT and performance results, regression/security matrix, analysis and limitations |
| 8 | Deployment/restore evidence, thesis final, defense script and release archive |

## 6. Weekly status template
Date/week; sprint goal; accepted stories (IDs); work in progress; failed/pending tests; planned next; blocked decisions/owner; risks and scope changes; evidence links; reviewer feedback. Show actual completed vs planned, not optimistic percentages. Baseline decisions and schedule revisions go to document 11.
