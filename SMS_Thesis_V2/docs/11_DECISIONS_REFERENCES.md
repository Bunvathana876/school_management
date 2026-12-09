# 11 | Decision register, validation checklist and references
**Proposed baseline.** D = decision requiring user/supervisor/school confirmation. None marked approved without evidence. `reference/original_playbook.txt` is the original user-provided 15-prompt plan. V2 adapts it; the additions below are recommendations, not facts about your school.

## 1. Decisions to approve before coding or publication
| ID | Proposed decision / unresolved question | Owner | Blocking point |
|---|---|---|---|
| D-01 | Single private Cambodian school, one campus, K–12 MVP; short courses conditional; finance excluded. Confirm actual school and thesis scope/title. | Supervisor / student | G0 |
| D-02 | Confirm team size, available hours, university deadline, required methodology, chapter format, defense duration and language. 16 weeks assumed. | Supervisor / student | G0 |
| D-03 | Confirm grade levels, 6-3-3 structure, science/social science stream start grades, subjects, terms and calendar. Original prompt has inconsistent stream start (grade 10–12 vs 11–12). Use configuration, not fixed assumption. | Academic admin | G0/FR-08 |
| D-04 | Confirm attendance statuses, whether excused included, late weight, session denominator, 48-hour grace, warning 80%, cancellations and historical edits. Proposed values only. | Academic admin | FR-19–22 |
| D-05 | Obtain actual approved grading policy: exam types/frequency, weights, maxima, coefficients, A–F or other scale, pass threshold, missing/absent/retake, rounding and tie/cohort, annual promotion and graduation. Confirm multiple annotated worked examples. | Academic admin/school sponsor | FR-23,26,27,15 |
| D-06 | Obtain anonymized official report card specimen and Khmer terminology, signature/issue rules. No claim sample is official. | Academic admin | FR-29 |
| D-07 | Verify guardian authority, link grant/revoke, identity recovery and privacy/minimum fields/retention; confirm school/university participant ethics. | School sponsor/supervisor | G0, FR-11, research |
| D-08 | Confirm separation super admin vs academic admin; role change constraints, who may approve/lock/correct, second approver if available, term correction workflow. | School sponsor/IT | G1/G4 |
| D-09 | Confirm half-open dated enrollments and same-curriculum transfers only in MVP; cohort date and handling cross-stream/withdrawn students. | Academic admin | G2/G4 |
| D-10 | Confirm school time zone, schedule days/hours, room capacity policy, classroom events and overlapping term/intake rules. | Academic admin | G3 |
| D-11 | Choose compatible runtime/PostgreSQL version (original prefers 18), dependency versions, hosting access and local/demo topology. | Student/IT | G1 |
| D-12 | Confirm 20m idle, 8h absolute, 5m step-up, admin MFA, recovery and key storage, restricted audit access, backup retention and RPO/RTO. | IT/school sponsor | G1/G7 |
| D-13 | Confirm UAT access and participant ethics, task comparison baseline, synthetic dataset and performance targets. | Supervisor/school | G0/G6 |
| D-14 | Confirm optional features and capacity after P0 gates; short-course model needs separate policy and schema review. | Supervisor/student | G5 |
| D-15 | Confirm publication snapshot fields and correction mechanism; published results immutable and all affected rank revisions applied atomically; approve retention rules. | Academic admin/IT | G4 |

Approval format: `Decision ID | Approved/rejected/revised | actual decision and reason | owner/date | affected requirements | evidence link`. Do not mark demo fixtures as validated official rules. If real school unavailable, supervisor may approve explicitly synthetic demonstration scope with documented limitations.

### Stage 1 technical implementation record — 03 December 2026

The user's explicit Foundation & Database Roles request authorizes that limited increment without approving unresolved school policy or all G0/G1 criteria. D-11's proposed psycopg 3 driver is revised to the requested **psycopg2-binary**; Python 3.12.12 and PostgreSQL 18.7 were used for foundation verification. Exact packages, commands and platform limits are in [Stage 1 evidence](STAGE_1_FOUNDATION.md). Hosting/production packaging choices remain pending.

The request's broad runtime DELETE grant conflicts with its instruction to strictly follow ARCHITECTURE.md. The implementation retains the architecture's least-privilege boundary: an explicit core-table CRUD grant is narrowed by historical/audit revocations within the same transaction, and unreviewed future tables are denied. D-08 role powers, D-12 full sessions/MFA/operations and D-15 publication behavior are not approved or implemented by this foundation. FR-04, FR-05, FR-41 and FR-42 have partial foundation evidence only.

### Stage 2 technical implementation record — 03 December 2026

The user answered **“Follow ARCHITECTURE.md models (recommended)”** to the explicit schema conflict question. This authorizes the architecture-aligned model/seed increment: separate profiles/GuardianLink, versioned curricula and Decimal policies, not the historical simplified schema. Revision `0001`, field mappings, conservative serial write lock, actual tests and remaining workflow limits are in [Stage 2 evidence](STAGE_2_MODELS.md). This approval does not resolve school-policy decisions or the full G1–G4 gates.

The requested samples use grade 11–12 streams and unselected draft demo grading/attendance policy. They are not official MoEYS values. FR-40 is limited to three versioned sample course catalogs; D-14's full course module remains unapproved. MFA storage is reserved and disabled until encrypted-secret/key management is implemented. Future publication pointers await their actual tables. No dependency change, real child data, commit or deployment accompanies this increment.

### Stage 3A technical/permission record — 03 December 2026

The user explicitly answered **“Keep the architecture: super admin manages identity/security only (recommended)”** when asked about the conflicting academic student-read permission. This confirms that boundary for Stage 3A; it does not approve all remaining D-08 decisions. The architecture's atomic audit, server-authoritative sessions, phase-restricted MFA, safe action-bound step-up and scoped profile policies govern this increment. [Stage 3A evidence](STAGE_3A_SECURITY.md) records additive revision 0002, current APIs, observed tests and the exact deferred authentication/workflow scope. D-12 timeout/UA/operations limits remain the documented demonstration contract pending school review.

### Stage 3B technical implementation record — 03 December 2026

The user approved **“Approve cryptography with external key file”** and **“Use existing account login identifier”** in response to the encryption dependency and schema questions. The latter explicitly retained the architecture's 15–256-character passwords and server-authoritative phases. This authorizes the necessary pinned Fernet dependency and account login/code lookup; it does not authorize reuse of school-profile contact email or a new email-provisioning workflow. [Stage 3B evidence](STAGE_3B_AUTHENTICATION.md) records revision 0003, encrypted enrollment, server session transitions, shared throttles and tests. Recovery, production key custody/backup/rotation, school NAT/proxy limits and full D-12/G1 acceptance remain pending. No academic permission changes, real data, commit or deployment accompanied this increment.

### Stage 4 technical/permission record — 03 December 2026

The Stage 4 request authorizes the account/audit workspace within the already selected architecture and identity/security-only super-admin boundary. Its requested global grading/attendance thresholds and term locking conflict with that boundary and frozen-policy contracts; the implementation preserves the user's earlier explicit decision and denies `/admin/super/settings`. No new academic permission or school-policy approval is inferred.

[Stage 4 evidence](STAGE_4_SUPER_ADMIN.md) records revision 0004, expiring one-use credentials, immutable confirmation proposals, live step-up/state checks, soft deactivation, reset/session revocation, last-admin concurrency protection and the redacted audit viewer. Identity-verification checkboxes record administrator attestation; actual verification/delivery procedures, lost-authenticator recovery, retention, key custody and complete D-07/D-08/D-12/G1 acceptance remain pending. Local licensed Khmer fonts support account-name display; no dependency changes, external messages, real data, commits or deployments accompanied this increment.

### Stage 5A technical/scope record — 03 December 2026

The user explicitly answered **“K–12 plus course calendars; defer course enrollment (Recommended)”** to the short-course schema question under ARCHITECTURE §7.7. This authorizes calendar preparation only and leaves the separate course intake/enrollment schema and D-14 extension deferred. Earlier architecture-model and identity/security-only super-admin decisions remain in force; no combined academic/super-admin bypass, global subject grading defaults or account/profile merger is introduced.

[Stage 5A evidence](STAGE_5A_ACADEMIC_SETUP.md) records revision 0005, academic setup, minimal profile registration, dated capacity-safe enrollment/transfers and step-up-protected verified guardian authority. Guardian verification references are synthetic in tests; checkbox attestation does not approve the actual school's D-07 procedure. D-03/D-09/D-10 policy ratification, full profile/teacher lifecycle and complete G2 remain open. No dependencies, real data, external messages, commits or deployments were added.

### Stage 5B technical/scope record — 03 December 2026

The user explicitly answered **“Keep architecture: profiles and non-secret summary (Recommended)”** and **“Require every row valid (Recommended)”** to the credential-export/account-authority and partial-import conflicts. This authorizes the requested CSV P1 increment only: independent student/teacher/guardian profiles, K–12 enrollment and pending guardian relationships, with an all-or-nothing commit and a non-secret summary. Existing role separation, verification, activation and short-course deferral decisions remain in force.

[Stage 5B evidence](STAGE_5B_CSV_IMPORT.md) records revision 0006, bounded expiring creator-owned server jobs, optional profile contacts, duplicate/capacity revalidation, redacted atomic audit and verification. Server-side immutable jobs replace a client-carried preview token. The operator must schedule expiry cleanup; native-reader/localized UX review, actual guardian verification/retention procedures and full G1/G2 remain pending. No new dependencies, real data, external messages, commits or deployments accompany the increment.

### Stage 5C technical/scope record — 04 December 2026

The user's timetable request explicitly prioritizes ARCHITECTURE.md. Its same-term overlap wording is implemented using the existing global actual-occurrence contract (FR-17/architecture §8.2), so shared resources cannot collide across calendars. Earlier independent-profile and identity/security-only super-admin decisions remain in force. Prospective removal ends future lessons; linked revisions preserve prior occurrences and attendance. No historical correction bypass or role expansion is introduced.

[Stage 5C evidence](STAGE_5C_TIMETABLE.md) records migration 0007, explicit assignment creation/listing needed by the builder, conflict feedback, weekly class/teacher views, audited print/CSV and PostgreSQL/concurrency/browser verification. New assignments and lessons start after the Phnom Penh business date. Course slots, calendar cancellations, teacher portal, broader assignment lifecycle and complete G2/G3 remain deferred. D-03/D-10 school-calendar approval is not inferred from synthetic tests. No dependencies, real data, external messages, commits or deployments accompany this increment.

### Stage 6A technical/scope record — 04 December 2026

The user explicitly selected architecture attendance rules: initially unmarked, explicit reviewable Mark all present, deadline from scheduled lesson end and frozen-policy rates. They selected an existing compatible frozen policy prerequisite and deferred setup/freezing. Prior identity/security-only super-admin and academic-admin-only correction permissions remain unchanged. This technical choice does not approve D-04/D-08 school rules. Existing draft seed late weight 0.5 is left intact; the new present-plus-late workflow requires late weight 1 and blocks incompatible policies.

[Stage 6A evidence](STAGE_6A_ATTENDANCE.md) records revision 0008, teacher dashboard/mobile attendance, policy provenance, staged immutable amendments, scoped rates, 563 passing PostgreSQL regression tests and synthetic browser checks. Correction confirmation is performed by the initiating academic admin after fresh authentication; independent reviewer separation is not implemented. Published/locked terms, holidays/calendar setup, expired incomplete-draft recovery and complete G3 remain deferred. Legacy attendance without policy provenance requires reviewed repair; no invented backfill. No dependencies, real data, external messages, commits or deployments accompany the increment.

### Stage 6B technical/scope record — 04 December 2026

The user explicitly chose **“Include versioned policy setup/freezing (Recommended)”** after the draft-assessment versus frozen-score prerequisite was explained. The existing architecture decisions continue to govern frozen term coefficients/thresholds, Decimal precision, common curriculum assessments, competition ranking and academic-admin authority. New policy forms remain labeled demonstration; no verified official MoEYS scale or school approval is inferred. The short-course request is implemented as an isolated weighted-percentage/pass-fail calculator, preserving the earlier separate-schema/enrollment deferral.

[Stage 6B evidence](STAGE_6B_GRADING.md) records 0009, typed attendance/score CorrectionRequest targets, review transitions, teacher-owned drafts/submission, immutable score overlays and unpublished approved-score cohort previews. Exact proposal step-up and atomic GRADE_OVERRIDE preserve original scores and advance gradebook versions. Independent second review, approved/published corrections, selected-policy replacement and publication/reporting remain deferred. PostgreSQL and browser evidence includes 612 full-regression passes and 85 final targeted passes; no full G4 or D-05/D-08/D-15 approval is claimed. No dependencies, real data, external messages, commits or deployments accompany the increment.

### Stage 6C technical/report decision record — 05 December 2026

The user explicitly selected **“Include publication and snapshots (Recommended)”** and **“Sample reports; defer live short-course certificates (Recommended)”**. This authorizes initial whole-term publication, immutable snapshots and the requested private PDF/class ZIP increment. Existing academic-admin-only authority, separate profiles, frozen demonstration policy and verified guardian boundaries remain in force. No official MoEYS layout, stamp, certificate or policy approval is inferred.

[Stage 6C evidence](STAGE_6C_REPORTS.md) records revision 0010, exact creator-owned proposal/step-up, source-version rechecks, atomic publication/term lock/audit, immutable snapshot downloads, bounded isolated rendering with local Khmer fonts, and current self/verified-parent access. Initial revision 1 only is supported; approved/published correction revisions, independent second reviewer, historical revision downloads, proposal retention/purge and archived renderer dispatch remain future reviewed work. Short-course rendering is an offline sample template, preserving the separately deferred enrollment/schema decision. D-05/D-06/D-07/D-08/D-15 and full G4 remain open. No dependencies, production credentials, real child data, commit or deployment were introduced.

## 2. Changes from original playbook
| Original | V2 recommendation | Rationale |
|---|---|---|
| Production-ready Zero Trust and two tracks upfront | Secure thesis demo, Zero Trust-inspired; K–12 required, short courses conditional | Avoid unproven compliance and scope overload |
| User table contains student/teacher/parent data | Separate profiles and nullable user link, verified guardian relationship | Academic record persists without login; restrict fields |
| Super and academic admin share many academic routes | Separate permissions; super admin identity/audit only by default | Least privilege; confirm school roles |
| User-agent binding treated as hijacking detection | Revocable server-side sessions; user-agent weak risk signal | UA not strong proof of identity |
| MFA verify route public; session redirects | Explicit pending auth phases; TOTP replay prevention and recovery; step-up confirmation not POST replay | Prevent bypass/redirect loops |
| Audit helper commits independently; old/new JSON | Atomic domain/audit transaction, field allowlist, redaction, runtime append-only | Prevent inconsistent history and secret leak; DB owner still trusted |
| Runtime broad DELETE grant | Explicit least privilege, no historical/audit delete | Match historical integrity and tested grants |
| Global grading thresholds, subject Float coefficient | Versioned term policy and Decimal/NUMERIC, normalized maxima, validated weights | Preserve historical calculations and precision |
| Slot overlap limited to same term | Across overlapping actual recurrence dates; concurrent resource locks | Avoid cross-term collisions and race |
| Attendance defaults present | Unmarked; explicit roster confirmation, actual sessions, holiday/cancellation | Avoid false presence/absence |
| Draft/submitted/overridden marks | Submission, return, approve, immutable published snapshots, staged revisions | Distinguish approval/publication and preserve history |
| Mid-term transfer only | Dated placement, progression, withdrawal/graduation; same-curriculum transfer for MVP | Support lifecycle across years |
| Bulk credential CSV | P1 CSV preview/revalidation, no plaintext credential export | Reduce risk |
| Report called official | Sample until school approves format/policy; snapshot-based bilingual individual PDF | Avoid unsupported official claim |
| Testing mainly prompt 13 | Test each increment; PostgreSQL, access and concurrency, UAT, restore | Earlier defect detection and evidence |
| Architecture only source of truth | Charter, SRS, process, ERD, UX, backlog, sprints, tests, research and decision log | Traceable thesis project governance |

## 3. Public technical and academic reference starting points
These sources were used for the high-level framing of security; they do not validate the school's academic policy. Record access date and university citation style in final thesis. Source content is paraphrased. No external standard compliance certification is claimed.

1. Rose, S., Borchert, O., Mitchell, S., & Connelly, S. (2020). *Zero Trust Architecture*. NIST SP 800-207. https://csrc.nist.gov/pubs/sp/800/207/final ; DOI https://doi.org/10.6028/NIST.SP.800-207 . Resource-centric protection and no implicit network trust inform the design. Application controls alone are not a complete enterprise ZTA.
2. OWASP Foundation. *Application Security Verification Standard (ASVS)*, v5.0.0 release (2025), project https://owasp.org/projects/ASVS and https://asvs.owasp.org/ . Use selected versioned web-app security requirements as a verification reference; complete mapping and testing are future tasks, not claimed here.
3. WCAG 2.2 (W3C) https://www.w3.org/TR/WCAG22/ — proposed accessibility reference for implementation; full conformance not assessed.
4. School policy sources to obtain: actual MoEYS/school curriculum and grade/stream documents, examination and marking policy, calendar, attendance and promotion rules, report card specimen and school-approved guardian verification. No current authoritative grading scale or subject coefficients verified for the target school; A–F and 80% warning examples from original playbook are provisional demonstration values. Do not cite them as official MoEYS rules.
5. Technical implementation references to review and pin at G1: Flask documentation https://flask.palletsprojects.com/ ; PostgreSQL documentation https://www.postgresql.org/docs/ ; SQLAlchemy documentation https://docs.sqlalchemy.org/ ; Alembic https://alembic.sqlalchemy.org/ ; WeasyPrint documentation https://doc.courtbouillon.org/weasyprint/ ; Pytest https://docs.pytest.org/ . These links are reference pointers, not confirmation of particular compatible releases. Confirm versions and test dependencies in your environment.

## 4. Outstanding limitations
No actual school interviews, official academic calculation validation, university approval, live deployment or real-user evaluation performed. Prototype role navigation is illustrative. Starter rule code/test results cover only initial domain functions and fail-closed app factory as recorded in `STARTER_TEST_RESULTS.md`; Stage 2 database model/bootstrap integration is recorded separately; current authentication and scoped sample-report workflows are recorded in their stage reports; full portals and official report approval remain incomplete. Estimates and target metrics are provisional. System design needs human review, especially concurrency locks, result correction transactions and school privacy/retention. Final thesis must describe actual implemented behavior and observed results, not proposed features as completed.
