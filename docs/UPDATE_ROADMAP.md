# School Management System: next steps

Checked on 21 December 2026. The app is a working demonstration with synthetic data. Use the steps below before a school puts real student records into it. The [school pilot checklist](SCHOOL_PILOT_CHECKLIST.md) is the place to record approvals and pilot results.

## Review verdict

**Technically verified for a thesis demonstration and pilot; school sign-off and live host verification are still required before real student records.** The five roles, academic workflows, access checks, sample reports, local development setup, combined Docker HTTPS stack, PostgreSQL backup/restore drill, and CI checks (backend, integration, frontend, Compose, and all 7 Playwright E2E browser flows) are implemented and verified green. Do not add a large new feature now. Let the intended school complete policy sign-off and pilot validation first.

The remaining release gates are owned by the school and deployment operator: school approval of academic, guardian-access, and privacy rules (Step 1), a test-account school pilot (Step 3), an approved official report card template after sign-off (Step 4), and live-host verification with real DNS, TLS, and encrypted off-host backup restore (Step 5).

## What is already in place

- The root [Docker Compose stack](../docker-compose.yml) connects Nginx (TLS), Next.js, Flask, and PostgreSQL 18. Verified locally over HTTPS via [`./scripts/verify_docker_stack.sh`](../scripts/verify_docker_stack.sh) (`make verify-docker`): zero published ports on `web`/`db`, HTTP 308 to HTTPS, unknown host rejection, security headers, all 7 Playwright user flows over HTTPS (including login, MFA, Next.js sign-out, PDF downloads, attendance submit, and cross-role/IDOR denial), and a clean-database PostgreSQL 18 backup and restore drill (`alembic_version 0010` and Khmer UTF-8 round-trip verified identical). A live production host with real DNS/TLS still needs operator verification.
- [GitHub Actions](../.github/workflows/ci.yml) runs backend (702 tests) and integration (71 tests) with PostgreSQL 18, frontend typecheck/lint/build, Compose configuration validation, and the full 7-flow Playwright browser E2E suite on pushes and pull requests. [Run 50722905009](https://github.com/Bunvathana876/school_management/actions/runs/50722905009) passed all four jobs for commit `5853042`.
- [Playwright smoke tests](../frontend/web/e2e/smoke.spec.ts) cover anonymous redirect, academic admin MFA and Flask CSRF form access, teacher views and Next.js-to-Flask HTTPS sign-out, student cross-role API denial and own PDF download, parent linked-child PDF download, teacher attendance submission with reload persistence, and student/parent IDOR denial via changed object IDs.
- The Flask and Next.js interfaces have a shared visual style. Large backend modules were split into smaller files. Local development can start with `./scripts/dev.sh` or `make dev`.

## Step 1 — Approve the school's rules

**Owner:** School academic director and principal, with the developer recording the decisions.

1. Review the proposed K–12 grading formula, letter bands, ranking, and attendance rules. Review short-course rules only if short courses will be used.
2. Review a Khmer/English sample report card and decide the exact text, fields, layout, and signatures.
3. Record each approved rule, approver, and date in the [school pilot checklist](SCHOOL_PILOT_CHECKLIST.md). Record any disagreement as an open decision.
4. Confirm who may create or revoke guardian links, how a guardian is verified, and how student records are retained or removed. Record the responsible school owner and procedure before real data is imported.

**Complete when:** The school has signed off on the academic rules, report layout, guardian access, and student-data procedure. Until then, keep the sample report template and synthetic data.

## Step 2 — Match approved rules and finish browser checks

**Owner:** Developer. Use synthetic accounts and the seeded local database.

1. Compare the signed school rules with the demonstration policy. If they differ, implement and test the approved rules without changing frozen or published history. *(Pending Step 1 school sign-off.)*
2. **Verified (21 Dec 2026):** Full Playwright smoke suite passes locally (`cd frontend/web && npm run test:e2e` — 7/7 passed) and in GitHub Actions CI.
3. **Verified (21 Dec 2026):** Added and passed browser test submitting teacher attendance and confirming persisted marks and remark after reload.
4. **Verified (21 Dec 2026):** Added and passed browser test confirming student and parent access denial when tampering with `student_id` or another student's report `result_id`.
5. **Verified (21 Dec 2026):** On the combined Docker stack over HTTPS (`./scripts/verify_docker_stack.sh`), verified all 7 browser flows (login, MFA, Next.js HTTPS sign-out, permitted PDF downloads, teacher attendance submission, denied cross-role and IDOR requests), security headers, port isolation, and a PostgreSQL 18 backup and clean-database restore drill. Fixed a `Referrer-Policy` mismatch (`no-referrer` -> `strict-origin-when-cross-origin`) on Next.js routes that would otherwise block HTTPS CSRF-protected sign-out.
6. **Verified (21 Dec 2026):** Commands and results recorded above without credentials or real student data.
7. **Verified (21 Dec 2026):** Added the 7-flow Playwright smoke suite to [GitHub Actions CI](../.github/workflows/ci.yml) (`e2e` job passed green in run `50722905009`).

**Complete when:** Any rule changes from Step 1 are implemented and retested (all developer browser, HTTPS Docker, backup/restore drill, and CI checks are complete).

## Step 3 — Run a school pilot

**Owner:** School representatives and the developer.

1. Set up test accounts and synthetic records for all five roles. Do not import real students for the pilot.
2. Give administrators, teachers, students, and parent representatives the tasks in the [school pilot checklist](SCHOOL_PILOT_CHECKLIST.md). Run the pilot for one to two weeks.
3. Record whether each task passed, what confused users, and any defect that needs a fix. Recheck fixed defects with the same role.
4. Ask the school to accept the pilot or list the remaining changes before release.

**Complete when:** The school accepts the tested workflows and the release-blocking issues are resolved.

## Step 4 — Add an approved report template

**Owner:** Developer, after Steps 1 and 3.

1. Keep `k12-sample-v1` for existing sample publications. Create a separate version for the approved layout; do not rewrite published history.
2. Use the school's signed rules and layout to implement the new report contract and publication selection. Remove the **Sample / Demonstration** banner only from the approved version.
3. Test calculations, access control, historical sample downloads, Khmer rendering, and the new PDF output against the approved examples.
4. Record the template version, approval, test commands, and results.

**Complete when:** The school approves the generated PDF and the relevant tests pass.

## Step 5 — Verify a real deployment before real data

**Owner:** Deployment operator and school owner. The repository provides the stack; it does not provide a live host or school credentials.

1. Prepare the target host, DNS name, TLS certificate, protected secret files, and a separate PostgreSQL data volume. Review the root [environment example](../.env.production.example) and [Compose stack](../docker-compose.yml).
2. Build the images on the target architecture. Provision database roles, run migrations, and create the first admin through an approved procedure. Do not use the synthetic seed in production.
3. Verify HTTPS, expected host and header checks, login and MFA, each role's permitted and denied requests, PDF downloads, and that Flask/PostgreSQL are not directly exposed.
4. Configure encrypted backups and monitoring. Restore a backup into a separate empty database and confirm the restored data can be read.
5. Record the release version, test results, operator, school acceptance, and a rollback plan before importing real records. The [backend deployment guide](../SMS_Thesis_V2/docs/STAGE_8B_DEPLOYMENT.md) provides detailed database and backup procedures; check them against the root combined stack.

**Complete when:** The school and operator approve the host checks, restore drill, and release record. A green CI run alone does not complete this step.

## Step 6 — Decide optional features after the pilot

- Decide whether to enable the built-in opt-in parent notification channel and who will operate its credentials.
- Decide whether the school needs tuition or fee tracking. No fee module is included yet.
- Ask office staff whether the existing timetable and attendance exports meet their needs.

Record these choices in the [school pilot checklist](SCHOOL_PILOT_CHECKLIST.md). They are separate from the release checks above unless the school makes one a requirement.
