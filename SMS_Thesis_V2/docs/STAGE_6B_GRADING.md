# Stage 6B — Assessments, gradebooks and calculation previews

04 December 2026 · Technical increment implemented; school-policy and release acceptance remain pending.

## Scope and retained decisions

This increment covers FR-23–26, teacher gradebook navigation in FR-31, the **submitted/unpublished** score-amendment portion of FR-28, and FR-03–05 authorization, step-up and atomic audit. Supporting verification addresses NFR-03–07 and NFR-11/12/14. The user explicitly selected **“Include versioned policy setup/freezing”**, extending the Stage 6A prerequisite into an academic-admin workflow.

The earlier architecture decisions remain in force: independent accounts/profiles; academic-admin academic authority and identity/security-only super admins; Decimal and frozen policy coefficients/thresholds; common curriculum assessment definitions; competition ranking; preservation of originals. `SchoolSetting` and global subject coefficients do not determine grades. The requested A–F example is not verified official MoEYS policy. Policy creation/editing in this UI remains explicitly **Demonstration**; no school approval is inferred from a freeze click or synthetic test.

The separately reviewed short-course enrollment/schema remains deferred. The requested short-course calculation is implemented as a **pure weighted-percentage/pass-fail helper**, with no course enrollment, grading tables, routes, certificates or K–12 ranking reuse. No dependencies were added. Publication, result snapshots, reports and family portals remain outside Stage 6B.

## Setup and use

Academic administrator → **Grading** → term → **New demonstration policy**. Configure descending A–F thresholds, pass threshold and attendance warning/window/excused handling. A–F band thresholds are whole percentages in this editor; pass/warning values, maxima, weights, coefficients and scores accept bounded decimal strings with at most four decimal places. Rounding is explicitly `ROUND_HALF_UP_2DP`, rank is `competition`, cohort is `term_end`, and unresolved scores block calculations. Late attendance counts fully as attended. Existing policies, including the old seed's draft late weight 0.5, are never silently rewritten.

Add or update each curriculum-subject coefficient, then configure its common assessments: code, name, kind, date, maximum and weight. Monthly exam, semester exam, quiz and final project are supported. Definitions apply to all classes using that curriculum subject, so same-curriculum transfers retain the same assessment identity. Draft assessment totals may be below 100 while being assembled; saving cannot exceed 100 and freezing requires **exactly 100 per configured subject**, with every required curriculum offering represented. No removal of referenced history is exposed; mistaken draft configurations can be edited or replaced by another draft policy version.

**Review & freeze policy** requires fresh action/version-bound password/TOTP authentication, a displayed complete policy and explicit confirmation. Child edits increment the draft policy's version, invalidating older freeze confirmations. Domain validation, current term state and source version are checked again inside the transaction. Frozen policies/children are immutable; freezing selects the policy for the term. Replacing an already-selected policy is blocked in this UI and needs a separately reviewed version/recalculation workflow. Gradebooks and policy-bound attendance pin their selected policy at the database layer.

Open a gradebook under **Gradebook review & setup**, choosing an existing dated teaching assignment. It requires an open K–12 term with a complete compatible selected frozen policy. Repeated creation returns the same unique assignment/policy book. The teacher's **Gradebooks** directory shows only their own active responsibility. No implicit public academic access is added.

## Teacher entry, submission and review

Each assessment has a dated student roster and a score table, presented as cards on small screens. Initial state is **Missing**, never an implicit zero. Recorded scores must be finite and within `0..assessment.max_score`. Missing and absent require blank numeric values; absent is explicitly unresolved. Exemption/reweighting and retakes remain disabled because their denominator/provenance policy is not approved. Future assessment scores cannot be recorded. Dates use Asia/Phnom_Penh; actor timestamps remain aware UTC.

`can_teacher_grade_assessment()` is enforced for assessment reads and each student/assessment/enrollment mutation, including expected score versions. The service repeats current authentication, assignment, term, ownership and state checks inside its transaction. A later inactive student profile does not erase historical assessment-date enrollment; teacher responsibility itself must still authorize access. Unique student/assessment storage prevents duplicates across transfers. Teachers enter only assessments covered by their assignment and the student's enrollment date, never another class's score.

Save each assessment draft, then explicitly **Submit final grades** for the whole gradebook. Missing/future scores block submission; an explicitly absent mark can be submitted for administrative resolution but blocks approval/calculation. Submission locks teacher entry. Academic administrators approve a complete fully recorded book or return a submitted book with a mandatory review reason. The teacher explicitly reopens a returned book before editing. Source versions prevent stale saves, submissions and reviews. Approved books stay read-only in this increment; returning/correcting an approved book is deferred to the later approval/publication revision workflow.

Books containing applied score amendments cannot be returned to an editable draft: further changes use another amendment, preserving source provenance. Review reasons and transitions remain in audit. No hard-delete route exists.

## Submitted-score amendments

An academic admin prepares an exact changed recorded score with a 10–500-character reason. The proposal is a typed `CorrectionRequest`, bound to the initiating account/auth version, original score and book versions, prior applied amendment, and a 15-minute expiry. At most five live pending correction proposals may be open for the creator. Exact-action step-up and an explicit confirmation POST apply it; route scope prevents attendance proposals from entering grade confirmation or grade proposals from entering attendance confirmation.

Applying changes the effective score through an immutable overlay. Original StudentScore and previous amendments remain intact. The book version advances so a review form opened before the amendment cannot approve it silently. The book remains submitted and must still be reviewed. Stale/conflicting/expired proposals fail, and repeated/concurrent confirmation of the same applied proposal is idempotent. The initiating academic admin confirms after fresh authentication; this is not an independent second-reviewer approval claim.

`GRADE_OVERRIDE` records allowlisted old/new status and exact decimal score strings, amendment reference and required reason. Domain changes, book version and audit commit together; audit failure rolls them all back. Academic reads are audited before release; super-admin audit viewing retains its existing academic-payload redaction. No credentials or complete student profiles enter these payloads. Published/locked terms, cancelled attendance and approved gradebook revisions are not bypassed.

## Calculation contract

`app/services/grading_service.py` composes the existing tested pure helpers:

- `calculate_k12(subjects, thresholds, pass_threshold)`: subject inputs are `(AssessmentMark sequence, coefficient)` pairs. Normalize each score by its own maximum, apply assessment weights summing to 100, multiply subject percentages by frozen coefficients, and divide by total coefficients. Full intermediate Decimal precision is retained; round only final term average to two decimals with HALF_UP. Classify/pass against that rounded value.
- `calculate_short_course(marks, pass_threshold)`: independently weighted normalized percentage and pass/fail, using the explicit supplied threshold; no class rank or database effect.
- `calculate_class_results(section_id)`: academic-admin-only unpublished preview, using the selected compatible frozen term policy, common assessments, effective amended scores, approved gradebooks and the section's enrollment cohort on `term.end_exclusive - 1 day`. All configured policy subjects in the curriculum contribute; individual elective selection is not implemented. Incomplete/unresolved students show blockers and have no average/letter/outcome/rank. Competition ranking is **1, 2, 2, 4** on rounded complete averages; preview ranks are explicitly limited to complete students and are not official results.

The preview does not publish, issue snapshots, check all publication readiness (including attendance completeness), or expose results to teachers/families. It blocks published/locked-term live recalculation. Future publication/reporting must consume the effective amendment layer, never raw StudentScore alone.

Verified examples: quiz 18/20 at 20% plus exam 64/80 at 80% gives 82%; subjects 82×3, 76×2 and 90×1 yield **81.33 / B / Passed**. In the browser, a quiz amendment from 18 to 19 changed math to 83%; math coefficient 3 and English 90 coefficient 1 yielded **84.75 / B / Passed**. Short-course 49.995 rounds to 50.00 and passes an explicit threshold of 50. This is demonstration behavior pending D-05 school validation.

Limits: policy/assignment reference lists 500; policy assessments 2,000; gradebook dated assessments 100, enrollments 500 and total cells 2,000; one assessment per edit request; class cohort 500 and preview projected score cells 50,000. Existing request-size/form bounds also apply and may reject a large form before a roster limit. Gradebook directory caps at 100 and reports overflow; term/version directories show up to 100. Search/pagination for larger grading catalogs and load certification remain future work.

## Routes

All admin paths below are under `/admin/academic` and require `academic_admin`.

| Route | Behavior |
|---|---|
| GET `/grading`; GET `/terms/<term_id>/policies` | Setup/preview navigation and policy versions |
| GET/POST `/terms/<term_id>/policies/new`; `/policies/<policy_id>/edit` | Demonstration draft policy configuration |
| GET/POST `/policies/<policy_id>` | View complete policy; add/update subject coefficient |
| GET/POST `/policy-subjects/<offering_id>/assessments/new`; `/assessments/<assessment_id>/edit` | Common assessment draft definitions |
| GET/POST `/policies/<policy_id>/<expected_version>/freeze` | Fresh proof, full review and explicit freeze/select |
| GET/POST `/gradebooks`; `/gradebooks/<book_id>?assessment=<id>` | Open unique book, view dated scores, approve/return submitted book |
| GET/POST `/scores/<score_id>/correction`; `/grade-corrections/<correction_id>/confirm` | Stage exact score proposal, then fresh-proof confirmation |
| GET `/classes/<section_id>/results/preview` | Unpublished authorized cohort calculation |

Teacher-only routes: GET `/teacher/gradebooks` and GET/POST `/teacher/gradebooks/<book_id>?assessment=<id>`. POST intents are save assessment draft, submit complete book and reopen an explicitly returned book. Every unsafe method uses CSRF; no GET mutates academic state. Forms validate on the server; templates escape inputs. Service transactions reauthorize current state under the established shared PostgreSQL lock. No new JavaScript or relaxed CSP is needed; native selects avoid Bootstrap data-URL icons.

## Migration and historical integrity

Revision **0009** follows 0008 and adds no table. It extends CorrectionRequest with nullable `target_score_id` (FK), `expected_gradebook_version` and an index. Existing attendance `target_id`/`expected_session_version` become nullable only for the score variant. A typed-target CHECK requires exactly the correct attendance or score FKs/version fields. Existing attendance rows and their proposal/history data are unchanged; the attendance service now explicitly filters its type. No earlier migration was edited.

New PostgreSQL guards enforce allowed gradebook review/return transitions, valid active reviewer and required return reason, immutable submitted scores, recorded score date/range, immutable staged score proposals and terminal history, current creator/auth version, exact base/source versions, changed bounded score, expiry, unpublished open term and selected frozen policy. The book's source identity stays immutable. Policy replacement after gradebook collection is blocked. Shared runtime database credentials are not human RBAC: per-user proof, CSRF, review authorization and audit transaction coupling remain application responsibilities.

Drain workers/read transactions and run migrations using the established separate owner process:

```bash
# SMS_MIGRATION_DATABASE_URL is supplied only to the migration process.
# Runtime DATABASE_URL must still use sms_app_user.
.venv/bin/flask --app run db upgrade
```

No external database was migrated. Existing correction table/sequence grants suffice; no broader runtime privileges were added. DELETE/TRUNCATE and audit UPDATE/DELETE remain denied; new functions are trigger-only with PUBLIC/runtime execution revoked. Empty downgrade restores exact prior guard definitions; downgrade refuses score proposals/amendments or gradebook review history. Populated history requires reviewed forward repair. No credentials, school data, commits or deployments accompany this increment.

## Executed verification

Python 3.12.12 / PostgreSQL 18.7 / macOS ARM64, disposable socket-only clusters. Migration-owner DDL and actual restricted runtime operations were exercised, including upgrade/downgrade, schema parity and privileges.

- Baseline grading/integrity/IDOR/rules/migration run: **126 passed, 8.54s**.
- Migration/integrity/attendance regression after 0009: **84 passed, 28.36s**.
- Full regression before the final preview-size guard: **612 passed, zero skipped, 125.78s** (49 new grading cases).
- Final grading/migration/IDOR run, including the new size-limit test: **85 passed, zero skipped, 26.44s**. The new grading module now contains **50 cases**.
- Final strengthened rollback check (audit failure after domain writes flush): **1 passed, 2.19s**, covering both draft scores and amendment application.
- Scoped Ruff, compileall and `pip check` passed. No dependency changes, repository-wide lint or branch-coverage percentage claimed.

```bash
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q --tb=short -o faulthandler_timeout=60
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q tests/test_grading_workflow.py tests/test_migrations.py tests/test_idor_policies.py --tb=short -o faulthandler_timeout=60
.venv/bin/python -m compileall -q app migrations tests
.venv/bin/python -m pip check
```

Tests cover complete/incomplete weights, maxima and nonfinite/precision limits; zero/missing/absent/exempt boundaries; frozen policy/child immutability; stale freeze after child changes; own-assessment/student/dated enrollment checks; unauthorized roles, foreign IDs and CSRF; draft/submit/return/reopen/approve; locked terms; concurrent draft writes and idempotent amendment apply; stale/expired/foreign-creator proposals and linked amendments; original score preservation, audit rollback/redaction and real runtime immutability; transfers and later profile archival; Khmer/HTML escaping; weighted examples, pass rounding, competition ties and incomplete cohorts; typed attendance/score isolation; actual migration parity/downgrade refusal and bounded previews. [Exact results and changed-file inventory](evidence/stage6b/test-results.txt).

Synthetic browser checks used the connected Playwright fallback after the Browser skill's execution tool was unavailable. Teacher sign-in, two assessment drafts, explicit final submission and read-only state were exercised at 390px. Admin MFA, exact immutable proposal, password/TOTP step-up, retained original 18 versus amended 19, approval and 84.75/B/Passed preview were verified at desktop width. TOTP reuse was rejected; a fresh step succeeded. A separate synthetic term was configured entirely through the policy/subject/assessment forms, then frozen through fresh proof and explicit confirmation. At 360/768px, the page stayed within the viewport; admin tables scroll in a labeled keyboard-focusable region, while teacher entry uses cards. Visible keyboard focus and local Khmer rendering were inspected.

Browser review corrected narrow mobile columns and Bootstrap data-URL icons blocked by CSP, without broadening CSP. A favicon 404 and expected failed-auth 422 were observed. Native Khmer terminology review, 200% zoom, screen-reader/contrast audit, large-school load and full school acceptance remain pending.

Screenshots use synthetic data only:

- [Mobile score entry](evidence/stage6b/gradebook-mobile.png)
- [Submitted read-only gradebook](evidence/stage6b/submitted-mobile.png)
- [Exact amendment confirmation](evidence/stage6b/amendment-confirm.png)
- [Amended and preserved original scores](evidence/stage6b/amendment-applied.png)
- [Unpublished calculation preview](evidence/stage6b/results-preview.png)
- [Frozen policy](evidence/stage6b/policy-frozen.png)
- [Mobile policy view](evidence/stage6b/policy-mobile.png)

No complete G4, official MoEYS correctness, independent correction approval, publication/reporting or production-readiness claim is made. This increment stops at the requested review gate.
