# SMS Next.js Frontend

A TypeScript / Next.js / Tailwind frontend for the existing Flask + PostgreSQL
school management system in `../SMS_Thesis_V2`, which is **read-only** and was
not modified.

Everything in this document was executed against the real backend and a real
PostgreSQL 18 database. Test counts are actual run output.

## Architecture

```
browser ──► Next.js (127.0.0.1:3100)
              │  renders dashboards, directories, portals (Server Components)
              │
              ├─ /api/*          ─► Flask JSON reads  (frontend/integration/api.py)
              ├─ /login /logout /mfa/* /change-password /step-up  ─► Flask forms
              ├─ every mutation + confirmation route                ─► Flask forms
              └─ /static/*                                         ─► Flask assets
                                   (all same-origin rewrites, server-side)
```

One origin. The browser only ever talks to Next.js, which rewrites backend
paths to Flask server-side, so the Flask session cookie stays first-party,
`HttpOnly`, `SameSite=Strict` and invisible to client JavaScript.

### Why reads are JSON and writes are not

The backend hard-codes which route names may handle authentication
(`PUBLIC_ENDPOINTS`, `PHASE_ENDPOINTS`) and binds every step-up proof to its
own Flask endpoint name, method and object id. Re-implementing those screens in
Next.js would require changing reviewed security configuration, so they are
deliberately **not** migrated. See "Not migrated" below.

### Security properties

* `frontend/integration/api.py` is read-only. It declares each endpoint with the
  backend's own `@role_required` / `@object_required`, so the five-gate request
  guard (live server session, phase, role, object policy, activity) runs before
  any handler. Data comes only from the original services, which re-authorize
  inside their own locked transactions and write their own audit records.
* No secrets are serialized: no password hashes, MFA secrets, session tokens.
* Flask's `Cache-Control: no-store` is preserved, so authenticated academic data
  is never cached or shared between accounts. PDFs and ZIPs keep `private, no-store`.
* Next.js never connects to PostgreSQL, never stores a token in `localStorage`,
  and never makes an access decision — navigation is presentation only. A link a
  role should not have still ends in `403` from Flask.
* CSRF, MFA, RBAC/ABAC, object-level checks and database triggers are untouched.

## Setup

Requires Python 3.12, Node.js 22+ and PostgreSQL 18 binaries.

```bash
# 1. Backend dependencies and the isolated local database
cd frontend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# Creates a private PostgreSQL 18 cluster in frontend/.runtime/pg,
# runs migrations, applies least-privilege grants and seeds the bootstrap admin.
python scripts/local_db.py init

# Synthetic demonstration data for all five roles.
python scripts/local_db.py seed-demo

# 2. Frontend dependencies
cd web
npm install
```

### Run

```bash
# Terminal 1 — Flask (loopback, no debug)
cd frontend && source .venv/bin/activate && python run.py        # 127.0.0.1:5001

# Terminal 2 — Next.js
cd frontend/web && npm run dev                                    # 127.0.0.1:3100
```

**Open http://127.0.0.1:3100** — not port 5001. Port 3100 is the application;
5001 is the backend it proxies to. (Port 5000 is avoided because macOS AirPlay
Receiver occupies it.)

Use **Language / ភាសា** in the workspace sidebar to switch the Next.js pages
between English and Khmer. The choice is saved in a browser cookie. Protected
Flask forms and PDF content retain their existing language presentation.

```bash
npm run build && npm run start   # production build
python scripts/local_db.py stop  # stop the local database
```

### Login

`scripts/local_db.py seed-demo` generates random passwords and TOTP secrets and
writes them to **`frontend/.runtime/credentials.json`** (mode `0600`, git-ignored).
Read that file for the current values:

| Role | Code | MFA |
|---|---|---|
| Super admin | `ADM-001` | required (TOTP) |
| Academic admin | `ACA-001` | required (TOTP) |
| Teacher | `TCH-001` | not enabled |
| Student | `STU-001` | not enabled |
| Parent | `PAR-001` | not enabled |

The two admin roles must pass TOTP; generate a code from the `totp_secret` in
that file (e.g. `python -c "import pyotp,json;print(pyotp.TOTP(json.load(open('.runtime/credentials.json'))['accounts']['ACA-001']['totp_secret']).now())"`).

All accounts, names and results are synthetic. Report cards are explicitly
marked Sample / Demonstration.

## Environment

`frontend/.env` is created by `local_db.py init`; see `.env.example`.
The Next.js app reads one optional variable:

| Variable | Default | Meaning |
|---|---|---|
| `SMS_BACKEND_URL` | `http://127.0.0.1:5001` | Flask origin the server proxies to |

## Testing

```bash
# Backend regression (real PostgreSQL). Uses the frontend interpreter (the
# backend's .venv has none) and writes no bytecode/caches into SMS_Thesis_V2.
frontend/scripts/test_backend.sh

# Verify SMS_Thesis_V2 is unchanged (empty diff = byte-identical source)
frontend/scripts/integrity.sh | diff - frontend/integrity/sms_source_before.sha256

# Integration-layer security tests (needs a seeded local database)
cd frontend && source .venv/bin/activate && \
  python -m pytest -q -p no:cacheprovider integration/tests

# Frontend
cd frontend/web && npm run typecheck && npm run lint && npm run build
```

Results are recorded in `docs/VERIFICATION.md`.

## Not migrated (by design)

These remain the original server-rendered Flask pages, reached through the
same-origin proxy. Links from the Next.js UI open them directly.

* Login, logout, MFA setup/verify, password change, step-up re-authentication.
* Every mutation: account create/edit/reset, academic record editors, enrollment,
  transfers, CSV import, teacher assignments, timetable editing, attendance
  marking, score entry, gradebook review, policy freeze, publication.
* Every sensitive confirmation, because step-up proof is bound to the original
  route name, method and object id.

Replacing them would mean editing reviewed security configuration inside
`SMS_Thesis_V2`, which is out of scope. See `docs/VERIFICATION.md` for the
remaining limitations.

## Layout

```
frontend/
  integration/api.py        read-only JSON layer (new)
  integration/tests/        its security tests (new)
  scripts/demo_seed.py      synthetic data via real services (new)
  scripts/local_db.py       local PostgreSQL lifecycle
  frontend_app.py           app factory overlay; registers the JSON layer
  templates/ static/        previous Jinja frontend, kept as a fallback
  web/                      Next.js application (new)
  docs/                     verification notes and screenshots
  integrity/                SHA-256 manifest of the untouched backend
```
