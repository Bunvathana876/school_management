# School Management System

A web-based school management demonstration for super admins, academic admins, teachers, students, and parents. It combines a Next.js workspace with a Flask backend and PostgreSQL database.

**New to this project?** Read the [plain-English project guide](doce/PROJECT_GUIDE.md) for the technology stack, role features, request flow, and current limits.

## What is implemented

- Super admins manage accounts and review audit logs.
- Academic admins manage school setup, enrollment, timetables, attendance review, grading, publication, and sample reports.
- Teachers see schedules, mark attendance, and work with gradebooks.
- Students and parents see permitted schedules, attendance, and published sample reports.
- The Next.js workspace supports English and Khmer and adapts to mobile screens.

School data and report cards in the local demo are synthetic. School-specific academic rules and report formats still need approval before real use.

## How it works

| Part | Technology | Responsibility |
| --- | --- | --- |
| Workspace | TypeScript, React, Next.js, Tailwind CSS | Dashboards, lists, and portals. |
| Backend | Python, Flask | Login, permissions, protected forms, and school rules. |
| Database | PostgreSQL, SQLAlchemy, Alembic | Stored records and schema migrations. |

The browser opens Next.js at `127.0.0.1:3100`. Next.js sends read-only `/api/*` requests and protected form routes to Flask at `127.0.0.1:5001`. Flask checks access and reads or writes PostgreSQL. Authentication and changes to school records remain in the Flask forms.

### Repository layout

- `SMS_Thesis_V2/` — Original Flask backend, migrations, domain rules, and tests.
- `frontend/integration/` — Read-only JSON endpoints used by Next.js.
- `frontend/web/` — Next.js workspace.
- `frontend/scripts/` — Local PostgreSQL and test helpers.
- `doce/` — Beginner-friendly project guide.

## Run locally

Requires Python 3.12, Node.js 22 or later, and PostgreSQL 18 binaries. From the repository root, install dependencies and create the synthetic local database:

```bash
cd frontend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/local_db.py init
python scripts/local_db.py seed-demo
cd web
npm ci
```

From the repository root, start the app in two terminals:

```bash
# Terminal 1 — Flask backend (127.0.0.1:5001)
cd frontend && source .venv/bin/activate && python run.py

# Terminal 2 — Next.js frontend (127.0.0.1:3100)
cd frontend/web && npm run dev
```

Open **http://127.0.0.1:3100**. Demo credentials are generated in `frontend/.runtime/credentials.json` (git-ignored). Keep that file private. Admin accounts also require a one-time MFA code. For setup details, see the [frontend guide](frontend/README.md).

## Run checks

From the repository root, run the backend and integration tests:

```bash
frontend/scripts/test_backend.sh
(cd frontend && . .venv/bin/activate && python -m pytest -q -p no:cacheprovider integration/tests)
```

Check the frontend:

```bash
cd frontend/web
npm run typecheck
npm run lint
npm run build
```

Backend tests use a disposable PostgreSQL cluster. The project has not been verified as a combined Next.js production deployment. See the [frontend verification notes](frontend/docs/VERIFICATION.md) and [backend guide](SMS_Thesis_V2/README.md) for details.
