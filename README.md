# School Management System

I am building a web app that helps a school keep its everyday work in one place. Instead of managing student records, class schedules, attendance, grades, and reports in separate files, each person signs in and sees the information they need.

This project is a **working demonstration**, built with private schools in Cambodia in mind. It uses example people and school records, not real student data. The interface supports English and Khmer.

## What does it do?

Imagine a school day:

1. An academic administrator sets up classes, assigns teachers, and prepares the timetable.
2. A teacher checks their schedule, records attendance, and enters scores.
3. The academic administrator reviews the work and publishes sample results.
4. A student sees their own schedule, attendance, and published results. A parent sees the same kind of information for a linked child.
5. A super administrator manages login accounts and reviews audit records.

The app checks each person's role before showing records or allowing changes. A parent cannot simply open another student's information by changing a link.

## What is ready today?

| Person | Available in the demo |
| --- | --- |
| Super administrator | Manage accounts and review audit logs. |
| Academic administrator | Manage school setup, classes, enrollment, guardian links, timetables, attendance review, grading, publication, and sample reports. |
| Teacher | View a schedule, mark attendance, and work with gradebooks. |
| Student | View their own schedule, attendance, and published sample reports. |
| Parent | View permitted information for a linked child. |

The workspace adapts to mobile screens. Login and changes to school data use protected forms. The local demo creates synthetic accounts and records so the roles can be explored.

**This is not ready for real school records yet.** The combined Docker stack and automated checks are in place, but the intended school still needs to approve its academic rules and report formats, test the workflows with users, and verify a live deployment. All generated report cards are marked **Sample / Demonstration**. Follow the [remaining steps](docs/UPDATE_ROADMAP.md) and [school pilot checklist](docs/SCHOOL_PILOT_CHECKLIST.md).

## How is it built?

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![Next.js](https://img.shields.io/badge/Next.js-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)

```text
Your browser → Next.js pages → Flask school rules → PostgreSQL database
```

I use TypeScript, React, Next.js, and Tailwind CSS for the pages people see. Python and Flask handle sign-in, permissions, forms, and school workflows. PostgreSQL stores the records. The browser uses one local address, and Next.js forwards requests to Flask behind the scenes.

For a closer look at the design and each role, read the [plain-English project guide](docs/PROJECT_GUIDE.md).

## Try it on your computer

You need Python 3.12, Node.js 22 or later, and PostgreSQL 18 binaries. Run these commands from the repository folder to install dependencies and create the local demo database:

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

Then start both servers with one command from the repository folder:

```bash
./scripts/dev.sh
# or: make dev
```

Or open **two terminals** if you prefer running them separately:

```bash
# Terminal 1: start Flask
cd frontend && source .venv/bin/activate && python run.py
```

```bash
# Terminal 2: start Next.js
cd frontend/web && npm run dev
```

Visit **http://127.0.0.1:3100**. The demo login details are generated in `frontend/.runtime/credentials.json`. Keep this file private; it is excluded from Git. Administrator accounts also need a one-time MFA code. The [frontend setup guide](frontend/README.md) explains the login steps.

## Run the checks

From the repository folder:

```bash
frontend/scripts/test_backend.sh
(cd frontend && . .venv/bin/activate && python -m pytest -q -p no:cacheprovider integration/tests)
```

From `frontend/web`:

```bash
npm run typecheck
npm run lint
npm run build
```

The backend tests use a disposable PostgreSQL database. See the [verification notes](frontend/docs/VERIFICATION.md) for earlier test and browser evidence.

## Project folders

| Folder | What is inside |
| --- | --- |
| `SMS_Thesis_V2/` | Flask backend, school rules, database migrations, and tests. |
| `frontend/integration/` | Read-only data endpoints for the Next.js pages. |
| `frontend/web/` | The pages people see in their browser. |
| `frontend/scripts/` | Local database and test helpers. |
| `docs/` | Project guide, update roadmap, and school pilot checklist. |
