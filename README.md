# School Management System

Web-based school management system for administrators, teachers, students, and parents. It uses the existing Flask + PostgreSQL backend with a Next.js + Tailwind workspace.

## What you can do

- View role-specific dashboards, academic records, and directories.
- Manage accounts, enrollment, timetables, attendance, scores, and other school workflows through the protected Flask forms.
- Switch the Next.js workspace between English and Khmer using **Language / ភាសា** in the sidebar. The choice is saved in a browser cookie. Flask forms and PDFs keep their existing language presentation.
- Use the workspace on desktop and mobile; data tables become cards on narrow screens.

## Structure

- `SMS_Thesis_V2/` — Original Flask backend, migrations, domain rules, and tests.
- `frontend/` — Flask read-only JSON integration, local PostgreSQL helper, and Next.js app in `frontend/web/`.

The browser uses the Next.js app on port `3100`. Next.js proxies API requests and protected Flask forms to the backend on port `5001`, so sign-in and write operations use the existing backend security rules.

## Quick Start

Requires Python 3.12, Node.js 22+, and PostgreSQL 18 binaries. Run these commands from the repository root:

```bash
# Backend dependencies and isolated local PostgreSQL database
cd frontend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/local_db.py init
python scripts/local_db.py seed-demo

# Next.js dependencies
cd web
npm ci
```

From the repository root, run the app in two terminals:

```bash
# Terminal 1 — Flask backend (127.0.0.1:5001)
cd frontend && source .venv/bin/activate && python run.py

# Terminal 2 — Next.js frontend (127.0.0.1:3100)
cd frontend/web && npm run dev
```

Open **http://127.0.0.1:3100**. The demo seed creates synthetic accounts for super admin, academic admin, teacher, student, and parent. Their generated credentials are in `frontend/.runtime/credentials.json` (git-ignored); admin accounts also require a TOTP code.

## Checks

From the repository root:

```bash
cd frontend/web
npm run typecheck
npm run lint
npm run build
```

For backend and integration test commands, environment settings, and demo login details, see the [frontend guide](frontend/README.md). The [original backend guide](SMS_Thesis_V2/README.md) covers the Flask application.
