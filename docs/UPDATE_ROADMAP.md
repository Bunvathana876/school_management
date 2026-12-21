# School Management System: next steps

Checked on 16 December 2026. The app is a working demonstration with synthetic data. Use the steps below before a school puts real student records into it. The [school pilot checklist](SCHOOL_PILOT_CHECKLIST.md) is the place to record approvals and pilot results.

## Review verdict

**Good foundation for a thesis demonstration; more work is needed for real school use.** The five roles, academic workflows, access checks, sample reports, local development setup, and automated checks are already present. Do not add a large new feature now. Finish the release checks below and let the intended school decide which extra features are useful.

The most important unfinished work is school approval of academic and privacy rules, browser tests for a saved teacher attendance change and a denied student-record request, a test-account pilot, an approved report card, and a verified live deployment with a successful backup restore. These are unverified gates, not confirmed defects. The existing Playwright smoke suite passed five flows in the 16 December UI handoff; this review ran `npm run typecheck` and `npm run lint` successfully. It did not rerun backend tests, the production build, Playwright, or a live deployment.

## What is already in place

- The root [Docker Compose stack](../docker-compose.yml) connects Nginx, Next.js, Flask, and PostgreSQL. Local container and HTTPS infrastructure checks are recorded; a live production host has not been verified.
- [GitHub Actions](../.github/workflows/ci.yml) runs backend and integration tests with PostgreSQL 18, frontend typecheck/lint/build, and Compose configuration validation on pushes and pull requests. [Run 49727672429](https://github.com/Bunvathana876/school_management/actions/runs/49727672429) passed for commit `d03e3f4`.
- [Playwright smoke tests](../frontend/web/e2e/smoke.spec.ts) cover anonymous redirect, academic admin MFA, teacher page views, a student denied access to an admin endpoint, and student/parent PDF downloads. They can be run with `npm run test:e2e` after starting a seeded app. They are not part of the current GitHub Actions workflow.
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

1. Compare the signed school rules with the demonstration policy. If they differ, implement and test the approved rules without changing frozen or published history.
2. Run the existing Playwright smoke suite against the local app with `cd frontend/web && npm run test:e2e`.
3. Add and run a browser test that submits teacher attendance and verifies the saved result.
4. Add and run a browser test that attempts to open another student's record using a changed object ID and confirms access is denied.
5. On the combined Docker stack over HTTPS, verify login, MFA, a permitted PDF download, and a denied cross-role request. The recorded container checks so far cover infrastructure, not all four of these user flows.
6. Save the commands, results, and any defects without credentials or real student data.
7. Once the two new browser tests pass reliably on a seeded app, add the smoke suite to CI so later changes are checked automatically.

**Complete when:** Each flow has recorded passing evidence, any failures are fixed and rerun, and the reliable smoke suite runs in CI.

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
