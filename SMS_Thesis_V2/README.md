# School Management System — Thesis Master Package V2.0

**Status:** proposed baseline for supervisor and school approval • 02 December 2026

**Working title:** Design and Implementation of a Secure Web-Based School Management System for Private Schools in Cambodia

This package translates your original Prompt 0–14 playbook into a traceable software engineering and thesis plan. It is a project repository starter, not a completed school system. The planning files are intentionally Markdown so GitHub, VS Code and AI coding agents can read and version them.

## Start here

| Sequence | File | Purpose |
|---|---|---|
| 0 | [Project charter](docs/01_PROJECT_CHARTER.md) | Scope, objectives, stakeholders, governance, assumptions and decisions |
| 1 | [Requirements](docs/02_SRS.md) | Numbered functional and nonfunctional requirements, acceptance criteria |
| 2 | [Business processes](docs/03_BUSINESS_PROCESSES.md) | Operational rules, exceptions, workflows and examples |
| 3 | [System design](docs/04_SYSTEM_DESIGN.md) | Architecture, ERD, schema, use cases, route contracts and permission matrix |
| 4 | [UI/UX specification](docs/05_UI_UX.md) and [interactive wireframes](wireframes/index.html) | Five roles, screen inventory, mobile states and clickable mockups |
| 5 | [Product backlog](docs/06_PRODUCT_BACKLOG.md) | User stories, acceptance criteria, dependencies, estimates, scope priorities |
| 6 | [Sprint plan](docs/07_SPRINT_PLAN.md) | Eight proposed two-week sprints, milestones and release gates |
| 7 | [AI agent build playbook](docs/08_AI_AGENT_BUILD_PLAYBOOK_V2.md) | Sequential implementation prompts and stop/go gates |
| 8 | [Development and testing](docs/09_DEVELOPMENT_TESTING.md) | Setup, test catalog, QA, deployment and restore plan |
| 9 | [Research and thesis evaluation](docs/10_THESIS_RESEARCH.md) | Research questions, methods, questionnaires, metrics and evidence |
| 10 | [Decisions and references](docs/11_DECISIONS_REFERENCES.md) | Validation checklist, comparison with original, bibliography |

## How to use

1. Read the charter and decision register; review with your supervisor. Interview a school administrator and teachers to validate the academic rules and actual workflow. Do not present assumptions as official MoEYS requirements.
2. Approve or revise scope and SRS. Resolve blocking decisions before designing migrations or publishing real reports.
3. Open `wireframes/index.html` in a browser. All displayed names and numbers are synthetic; navigation is illustrative, not connected to a database.
4. Review backlog and sprint capacity. Confirm which features are core, conditional or deferred. Do not start all modules at once.
5. Put the package in a new private Git repository. Ask your coding agent to read `AGENTS.md`, then start with Prompt 0 in the playbook. Prompt 0 is a review and baseline gate, not permission to generate the entire app.
6. Run the starter tests using the instructions below. Develop one reviewed, tested vertical slice at a time.

## Implemented foundation, authentication and administration

`app/services/rules.py` retains the pure Python domain kernel and its synthetic tests. Stage 1 adds the Flask factory/configuration, SQLAlchemy/Migrate/Login/CSRF extensions, default-deny guard, safe error templates and PostgreSQL owner/runtime provisioning scripts. Stage 2 adds 26 architecture-aligned models, Alembic revision `0001`, database integrity guards and the atomic `flask seed-initial` demo bootstrap. Health, packaged CSS/JS/fonts and the explicit login page are public; protected workspaces require full authentication. Stage 3A adds server-session validation, RBAC/step-up decorators, scoped ABAC and atomic request audit. Flask-Login accepts only a verified full server session. Stage 3B adds login, password changes, encrypted MFA, action-bound step-up, logout and five role landing pages. See [Stage 3B setup and evidence](docs/STAGE_3B_AUTHENTICATION.md) for revision 0003 and the external MFA key file. Stage 4 adds `/admin/super` account search, creation, role/status edits, one-use password reset and redacted audit review, protected by fresh action-bound confirmation. Revision 0004 adds credential/proposal history. Super admins still cannot change academic settings or terms. See [Stage 4 behavior, migration and evidence](docs/STAGE_4_SUPER_ADMIN.md). Stage 5A adds academic-admin setup, K–12 classes/enrollment/transfers and verified guardian authority at `/admin/academic`, with migration 0005 for bilingual class labels and setup guards. Short-course calendars are supported; course enrollment is deferred by explicit user choice. See [Stage 5A setup and evidence](docs/STAGE_5A_ACADEMIC_SETUP.md). Stage 5B adds CSV onboarding at `/admin/academic/import`, creator-owned expiring previews, atomic commit, pending guardian links and non-secret result downloads. See [Stage 5B behavior, migration and verification](docs/STAGE_5B_CSV_IMPORT.md). Stage 5C adds explicit dated teaching assignments and the academic-admin timetable builder, global teacher/room/class conflicts, future revisions/ending, and weekly class/teacher print and CSV views. Revision 0007 preserves historical occurrences; see [Stage 5C behavior and evidence](docs/STAGE_5C_TIMETABLE.md). Stage 6A adds teacher weekly/mobile attendance, explicit drafts/submission, frozen-policy deadlines, academic-admin amendments that preserve originals, and scoped attendance rates. Revision 0008 adds policy provenance and correction history; see [Stage 6A workflow, migration and evidence](docs/STAGE_6A_ATTENDANCE.md). Attendance requires a compatible frozen term policy. Stage 6B now adds demonstration policy setup/freezing, common assessments, teacher score entry/submission, academic review and immutable score amendments, plus unpublished weighted-average/letter/rank previews. Revision 0009 preserves attendance and score history; see [Stage 6B behavior, migration and evidence](docs/STAGE_6B_GRADING.md). Stage 6C adds complete-term publication preview, fresh-auth confirmation, immutable result snapshots and term locking; private K–12 PDF/class ZIP downloads and scoped student/guardian report lists. Revision 0010 preserves the publication history; see [Stage 6C behavior, migration and sample reports](docs/STAGE_6C_REPORTS.md). Reports are explicitly Sample / Demonstration. Short-course support remains a pure calculator plus offline sample template; live course certificates, published corrections, holiday management and official school approval remain deferred.

Stage 7 adds the [student and parent portal](docs/STAGE_7_PORTAL.md) with scoped overview, timetable, attendance, published results and private sample PDF downloads. It does not require a migration.

Use Python 3.12 (verified with 3.12.12) and the pinned dependencies:

```bash
python3.12 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pytest -q
cp .env.example .env
# Supply a freshly generated SECRET_KEY and runtime DATABASE_URL in .env.
python run.py
```

Sign-in: `http://127.0.0.1:5000/login` after migrations, key configuration and local seed. Health endpoint: `http://127.0.0.1:5000/health`. `run.py` binds to loopback without debug and is development-only. Factory construction does not connect to the database or run migrations. The runtime URL must use `sms_app_user`; owner URLs and SQLite are rejected. See [Stage 1 setup, database roles and verification](docs/STAGE_1_FOUNDATION.md) for provisioning, protected password setup, post-migration grants and production configuration requirements.

PostgreSQL tests require `SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin python -m pytest -q`; without that variable, database tests are explicitly skipped. The fixture creates and removes its own socket-only disposable cluster, ignoring external database URLs. No existing database is used. A test run with skipped PostgreSQL tests is not database acceptance.

## Stage 8B: deployment and backups

1. **Local:** Follow the [local setup, migration and test steps](docs/STAGE_8B_DEPLOYMENT.md#local-setup-migrate-and-test). Keep owner credentials out of the web runtime.
2. **Production host:** Prepare Docker, TLS and separate secret files, then validate Compose, build the web image and start only the database first. [Host setup](docs/STAGE_8B_DEPLOYMENT.md#prepare-a-deployment-host)
3. **Database and web:** Provision roles, run the one-shot migration, reapply least-privilege grants, and only then start Gunicorn and Nginx. Check HTTPS, published ports, and the security headers on the target host. [Deployment commands](docs/STAGE_8B_DEPLOYMENT.md#initialize-migrate-and-start)
4. **Backups:** Confirm encrypted storage, run the restricted backup job, and schedule it daily after a successful isolated restore drill. [Backup and recovery steps](docs/STAGE_8B_DEPLOYMENT.md#backup-schedule-and-recover)

## Verification evidence

[Stage 8A verification](docs/STAGE_8A_VERIFICATION.md) documents the isolated fixtures and test coverage for timetable, grading, sessions, object access and audit.

See [Stage 6C publication/report verification](docs/STAGE_6C_REPORTS.md) for the current increment: **646 full-regression passes and 81 final targeted passes, zero skipped**, with PostgreSQL, synthetic Khmer PDF and mobile evidence. [Stage 6B grading verification](docs/STAGE_6B_GRADING.md) preserves its earlier 612 full-regression and 85 targeted passes. [Stage 6A attendance verification](docs/STAGE_6A_ATTENDANCE.md) preserves its earlier 563-test result. [Stage 5C timetable verification](docs/STAGE_5C_TIMETABLE.md) preserves its earlier 518-test result. [Stage 5B CSV evidence](docs/STAGE_5B_CSV_IMPORT.md) preserves its earlier 473-test result. [Stage 5A evidence](docs/STAGE_5A_ACADEMIC_SETUP.md) preserves its earlier 407-test result. [Stage 4 administration and verification](docs/STAGE_4_SUPER_ADMIN.md) preserves earlier account/security evidence. [Stage 3B authentication behavior, key setup and results](docs/STAGE_3B_AUTHENTICATION.md) preserves authentication setup and earlier evidence. [Stage 3A security behavior and results](docs/STAGE_3A_SECURITY.md) preserves the earlier guard evidence. See [Stage 2 setup and results](docs/STAGE_2_MODELS.md) for migration/seed commands, model mappings, tests and limitations. [Stage 1 results](docs/STAGE_1_FOUNDATION.md) preserves foundation evidence. [Starter test results](STARTER_TEST_RESULTS.md) preserves historical evidence from 02 December. Neither the foundation tests nor the existing domain tests establish completion of the SRS or G1 identity/MFA gate.

## Proposed MVP boundary

Single school, one campus, Khmer/English interface; five roles; K–12 academic structure, student lifecycle, teacher assignments, timetable, attendance, exams, grade publication, reports and read-only family portals. Finance, billing, LMS, payroll, transport, biometric attendance, native mobile apps and multi-tenant SaaS are excluded. Short courses, CSV import, leave requests and announcements are P1 features. The user explicitly authorized the limited Stage 5B CSV increment; other optional work and full release gates remain pending. The 16-week schedule is a planning assumption, not a confirmed university deadline.
