# School Management System: project guide

This guide describes what is implemented in this repository as of 12 December 2026. It is a school management demonstration with separate workspaces for administrators, teachers, students, and parents. The example data and report cards are **synthetic**; they are not approved school records.

## The short explanation

The project has two main parts:

1. **Next.js frontend:** the pages people see when they open the app.
2. **Flask backend:** sign-in, permissions, school rules, form submissions, and database access.

PostgreSQL stores the data. The browser opens the Next.js app at `http://127.0.0.1:3100`. Next.js forwards backend requests to Flask at `http://127.0.0.1:5001` in the local setup.

```text
Person's browser
      |
      v
Next.js workspace (port 3100)
      |  read-only /api requests and protected Flask pages
      v
Flask application (port 5001)
      |  checks identity and permissions, applies school rules
      v
PostgreSQL database
```

The original backend can also run by itself on port `5000`. The combined frontend setup uses port `5001` because it adds JSON endpoints for the Next.js pages. See the [root README](../README.md), [frontend guide](../frontend/README.md), and [Flask app factory](../frontend/frontend_app.py).

## What the project uses

| Part | Technology | What it does |
| --- | --- | --- |
| Frontend | TypeScript, React 19, Next.js 16 | Renders dashboards, lists, and portals. |
| Styling | Tailwind CSS 4, Lucide icons | Provides the layout, responsive styles, and icons. |
| Backend | Python 3.12, Flask 3 | Handles login, protected pages, forms, and school workflows. |
| Database | PostgreSQL 18 | Stores accounts, profiles, classes, attendance, grades, and audit records. |
| Database access | SQLAlchemy, Flask-SQLAlchemy, psycopg2 | Connects Python services and models to PostgreSQL. |
| Schema changes | Alembic, Flask-Migrate | Applies versioned database migrations. |
| Authentication | Flask-Login, server-side sessions, PyOTP | Manages login and multi-factor authentication. |
| Form protection | Flask-WTF, WTForms | Validates forms and checks CSRF tokens on writes. |
| Reports | WeasyPrint | Generates sample PDF reports. |
| Tests | pytest, TypeScript, ESLint, Next.js build | Checks backend behavior and frontend code. |
| Backend deployment files | Docker Compose, Gunicorn, Nginx | Describe a production backend setup; they do not deploy the Next.js app by themselves. |

Versions come from [Python requirements](../SMS_Thesis_V2/requirements.txt) and [frontend package.json](../frontend/web/package.json). The deployment setup is in [docker-compose.yml](../SMS_Thesis_V2/docker-compose.yml).

## What each person can do

| Role | Main implemented work |
| --- | --- |
| Super admin | Manage user accounts and review security audit logs. |
| Academic admin | Manage school setup, classes, enrollment, guardian links, CSV import, teaching assignments, timetable, attendance review, grading, publication, and sample reports. |
| Teacher | See a schedule, mark attendance, and work with gradebooks. |
| Student | See their own overview, schedule, attendance, and published sample reports. |
| Parent | See permitted information for a linked child, including schedule, attendance, and published sample reports. |

The visible menu is only navigation. Flask checks the user's role and access to each record on the server. The route groups are in [backend blueprints](../SMS_Thesis_V2/app/blueprints/) and the frontend menu is in [navigation.ts](../frontend/web/src/lib/navigation.ts).

## How a request works

- **Reading information:** a Next.js page requests a `GET /api/...` endpoint from Flask. For example, `/api/session` returns basic information about the signed-in user. These JSON routes are defined in [integration/api.py](../frontend/integration/api.py).
- **Changing information:** the user opens a protected Flask form. Flask validates the form, checks the CSRF token and permissions, then uses a service to update PostgreSQL. Account creation, attendance marking, grading, and publication still use these forms.
- **Signing in:** Flask handles login, MFA, password changes, and sign-out. Next.js forwards these paths to Flask so the browser uses one origin. See [next.config.ts](../frontend/web/next.config.ts) and [auth.py](../SMS_Thesis_V2/app/blueprints/auth.py).

This is a **hybrid interface**: some pages are Next.js pages and some are Flask pages. That is why a user may see two page styles while completing a workflow.

## Where to find things

| Folder | Purpose |
| --- | --- |
| `SMS_Thesis_V2/app/blueprints/` | Flask routes for each role and workflow. |
| `SMS_Thesis_V2/app/services/` | School rules and database operations. |
| `SMS_Thesis_V2/app/models/` | Database model definitions. |
| `SMS_Thesis_V2/migrations/versions/` | Database schema history. |
| `SMS_Thesis_V2/tests/` | Backend tests. |
| `frontend/integration/` | Read-only JSON routes and their tests. |
| `frontend/web/src/app/` | Next.js pages. |
| `frontend/web/src/components/` | Shared interface components. |
| `frontend/scripts/` | Local database and test helpers. |

## Run it locally

Install Python 3.12, Node.js 22 or later, and PostgreSQL 18 binaries. From the repository root:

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

Start two terminals from the repository root:

```bash
# Terminal 1: Flask
cd frontend && source .venv/bin/activate && python run.py

# Terminal 2: Next.js
cd frontend/web && npm run dev
```

Open `http://127.0.0.1:3100`. The demo account details are generated locally in `frontend/.runtime/credentials.json`; keep that file private. The two admin roles also require a one-time MFA code. See the [frontend setup guide](../frontend/README.md) for more detail.

## Current limits and status

- The local database and accounts are for demonstrations. They are not a production school database.
- School grading rules, report format, and some policy decisions still need approval by the intended school. PDF report cards are marked **Sample / Demonstration**.
- The repository contains a Docker Compose setup for the original Flask backend. A combined Next.js production deployment still needs its own setup and verification.
- English and Khmer can be selected in the Next.js workspace; Flask forms and PDFs keep their own existing presentation.
- In the latest local checks for this guide's codebase, 699 backend tests and 71 integration tests passed; frontend type checking, linting, and production build also passed. These checks do not replace testing with real school users or a production deployment.

For more detail, read [frontend verification](../frontend/docs/VERIFICATION.md) and the [backend README](../SMS_Thesis_V2/README.md).
