# System Update Roadmap

This checklist turns the system review into a step-by-step plan you can follow and check off as you upgrade the School Management System from a working prototype to a production-ready app.

---

## Priority 1 — High Priority (Production & Safety Foundation)

### 1. Add Next.js to Production Docker Deployment
**Why:** `SMS_Thesis_V2/docker-compose.yml` currently deploys only Flask, Nginx, and PostgreSQL. The Next.js frontend (`frontend/web`) and integration layer (`frontend/frontend_app.py`) are not wired into the production container setup yet.

- [x] Create a production `Dockerfile` for `frontend/web` (multi-stage build with `npm ci` and `npm run build`).
- [x] Add a `frontend` (Next.js) service and integration-enabled Flask service to a unified `docker-compose.yml`.
- [x] Configure Nginx to terminate TLS and route traffic cleanly to Next.js / Flask while preserving `X-Forwarded-Proto`, `Host`, and `HttpOnly` / `SameSite=Strict` cookies.
- [x] Test the full stack locally with Docker (`docker compose up --build`) and verify login, MFA, PDF downloads, and role restrictions over HTTPS. *(Verified container builds, read-only/non-root startup, TLS SNI enforcement, HTTP->HTTPS 308 redirect, `/health`, `/login`, Next.js static assets, and Next.js SSR -> Nginx:8080 -> Flask bridge.)*

**Done when:** One Docker Compose setup runs Nginx + Next.js + Flask + PostgreSQL end-to-end without manual dev servers.

---

### 2. Set Up CI/CD with GitHub Actions
**Why:** There is currently no `.github/workflows/` pipeline, so checks only run when you remember to run them manually.

- [x] Create `.github/workflows/ci.yml` triggered on `push` and `pull_request` to `main`.
- [x] Add a **Frontend** job that runs `npm ci`, `npm run typecheck`, `npm run lint`, and `npm run build` in `frontend/web`.
- [x] Add a **Backend & Integration** job with PostgreSQL 18 that runs `frontend/scripts/test_backend.sh` and `pytest integration/tests`.
- [x] Verify the workflow passes on GitHub and optionally enable branch protection on `main`. *(Verified green on GitHub Actions run `49726555621`: Backend & Integration on PostgreSQL 18, Frontend, and Docker Compose validation all passed.)*

**Done when:** Every push and pull request automatically runs frontend and backend checks on GitHub.

---

## Priority 2 — Medium Priority (Quality, UX & Maintainability)

### 3. Add Automated Frontend & End-to-End (E2E) Tests
**Why:** `frontend/web/src` currently has `0` automated test files; browser checks were done manually.

- [x] Add Playwright (`@playwright/test`) as a dev dependency in `frontend/web` (or a dedicated `e2e/` folder).
- [x] Write smoke E2E tests for core flows:
  - [x] Anonymous user redirected to Flask login.
  - [x] Admin login + MFA and dashboard load.
  - [x] Cross-role access denial (e.g., student/parent cannot open another student's record).
  - [x] Teacher attendance marking and gradebook view.
  - [x] Student/parent report card PDF download.
- [x] Run the E2E suite in CI or via a single `npm run test:e2e` command.

**Done when:** Core user journeys are verified automatically in a real browser.

---

### 4. Smooth Out the Hybrid UI Experience
**Why:** Next.js currently handles read-only dashboards and tables while create/edit/confirm forms jump back to Flask Jinja pages. This is safe, but can feel like two different apps to end users.

- [x] Audit visual differences between Flask Jinja pages and Next.js Tailwind pages (colors, spacing, fonts, header/sidebar).
- [x] Align Flask template styling with the Next.js design system as a quick consistency pass.
- [x] Decide which high-frequency forms (e.g., attendance marking, score entry) should stay on Flask vs. gradually migrate to Next.js while preserving CSRF and server-side authorization. *(Decision: Keep security-critical/CSRF forms on Flask Jinja with unified styling so zero-trust session/CSRF boundaries stay intact.)*

**Done when:** Navigating between read views and forms feels consistent across desktop and mobile.

---

### 5. Refactor Large Backend Modules
**Why:** A few backend files have grown past 1,000 lines, making them harder to read and maintain:
- `SMS_Thesis_V2/app/services/grading_service.py` (~1,315 lines)
- `SMS_Thesis_V2/app/blueprints/admin_academic.py` (~1,290 lines)
- `SMS_Thesis_V2/app/services/attendance_service.py` (~1,011 lines)

- [x] Split `admin_academic.py` into smaller blueprint modules by domain (e.g., setup/classes, enrollment, scheduling, grading/publication).
- [x] Split `grading_service.py` and `attendance_service.py` into focused helper modules without changing public behavior.
- [x] Re-run the full backend test suite (`frontend/scripts/test_backend.sh`) after each refactor to guarantee zero regressions.

**Done when:** Each module has a single clear responsibility and all existing tests still pass.

---

## Priority 3 — Before Real School Use (Policy & Features)

### 6. Real-School Readiness & High-Value Features
**Why:** Technical quality is strong, but real schools require approved academic policies and practical day-to-day workflows.

- [ ] Confirm the target school's official grading formula, passing rules, and Khmer/English report card layout. *(Checklist prepared in `docs/SCHOOL_PILOT_CHECKLIST.md`.)*
- [ ] Remove the **Sample / Demonstration** watermark from generated PDF report cards once the school approves the format. *(Keep `k12-sample-v1` intact for existing snapshots; switch to `k12-official-v1` upon school sign-off.)*
- [ ] Validate the prototype with real teachers, admins, and parents using test accounts and collect feedback. *(Pilot script prepared in `docs/SCHOOL_PILOT_CHECKLIST.md`.)*
- [x] Plan and build foundational next-phase school features:
  - [x] Parent/school notifications for absences or published results (`SMS_Thesis_V2/app/services/notification_service.py` — opt-in Telegram Bot & HTTPS webhook, zero-PII bilingual notices).
  - [ ] Student tuition / fee payment tracking (if needed by the school — decision tracked in `docs/SCHOOL_PILOT_CHECKLIST.md`).
  - [x] Printable class timetables (`/admin/academic/timetable/print`), timetable CSV export (`/admin/academic/timetable/export.csv`), and attendance summary CSV export (`/admin/academic/attendance/students/<student_id>/<term_id>/export.csv`).

**Done when:** The school signs off on academic rules, report formats, and pilot testing.

---

## Priority 4 — Quick Wins (Developer Experience)

### 7. Repository & Local Dev Cleanups
- [x] Rename the `doce/` folder to `docs/` and update links in `README.md`.
- [x] Add a root `Makefile` or `./scripts/dev.sh` script to start both Flask and Next.js with a single command instead of two manual terminals.
- [x] Keep the knowledge graph fresh by running `graphify update .` after code changes.

---

## Progress Tracker

| # | Item | Priority | Status |
| --- | --- | --- | --- |
| 1 | Production Docker for Next.js + Flask | High | Done |
| 2 | GitHub Actions CI/CD | High | Done |
| 3 | Playwright E2E tests | Medium | Done |
| 4 | Hybrid UI consistency | Medium | Done |
| 5 | Refactor large backend files | Medium | Done |
| 6 | School policy sign-off & features | Pre-launch | Tech ready (awaiting school sign-off) |
| 7 | `docs/` rename & one-command dev script | Quick win | Done |
