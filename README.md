# School Management System

Web-based School Management System with a Flask + PostgreSQL backend (`SMS_Thesis_V2`) and a Next.js + Tailwind frontend overlay (`frontend`).

## Structure

- `SMS_Thesis_V2/` — Core Flask + PostgreSQL backend, migrations, domain rules, and backend test suite (kept unmodified by the frontend overlay).
- `frontend/` — Flask read-only JSON overlay (`run.py`, port `5001`), local PostgreSQL 18 helper (`scripts/local_db.py`), and Next.js web app (`web/`, port `3100`).

## Quick Start

Requires Python 3.12, Node.js 22+, and PostgreSQL 18 binaries.

```bash
# 1. Backend overlay & isolated local PostgreSQL database
cd frontend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/local_db.py init
python scripts/local_db.py seed-demo

# 2. Next.js frontend dependencies
cd web
npm install
```

Run in two terminals:

```bash
# Terminal 1 — Flask backend (127.0.0.1:5001)
cd frontend && source .venv/bin/activate && python run.py

# Terminal 2 — Next.js frontend (127.0.0.1:3100)
cd frontend/web && npm run dev
```

Open **http://127.0.0.1:3100**. Demo credentials are generated locally in `frontend/.runtime/credentials.json` (git-ignored).

See [frontend/README.md](frontend/README.md) and [SMS_Thesis_V2/README.md](SMS_Thesis_V2/README.md) for full documentation and test commands.
