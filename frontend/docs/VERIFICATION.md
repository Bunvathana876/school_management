# Verification

All results below are from commands actually executed on 2026-12-07 against the
real Flask backend and a real local PostgreSQL 18 database. Nothing is simulated.
This is historical evidence. For the current combined Docker stack, CI, browser
tests, and remaining release steps, see the [update roadmap](../../docs/UPDATE_ROADMAP.md).

## Automated tests

| Suite | Command | Result |
|---|---|---|
| Backend regression (real PostgreSQL) | `pytest` in `SMS_Thesis_V2` with `SMS_TEST_PG_BIN` set | **699 passed, 0 failed, 0 skipped** (296 s, re-run after all review fixes) |
| Integration JSON layer (real database) | `pytest integration/tests` | **70 passed** (after review fixes) |
| TypeScript strict typecheck | `npm run typecheck` | pass, no errors |
| ESLint (`next/core-web-vitals`, `next/typescript`) | `npm run lint` | pass, no warnings |
| Next.js production build | `npm run build` | compiled successfully, 18 routes |

The integration suite covers, against live PostgreSQL:
anonymous denial (403, never an HTML redirect for JSON); each role reading only
its own endpoints; cross-role denial for every other endpoint; `Cache-Control:
no-store` and `X-Content-Type-Options: nosniff` on every response; no secret
keys in any body; the signed-in role reported correctly; unknown academic
resource denied; a student seeing only their own report; a parent's child
switcher limited to linked children; a student unable to impersonate another
child via `student_id`; report-card PDF authorized only for the owner (teacher
gets 403); mutations not exposed (POST → 400/405, never 2xx); logout revoking
API access; and reads being audited.

Defense-in-depth was confirmed by a mutation test: temporarily widening a JSON
endpoint's `@role_required` to include `teacher` still produced a `403`, because
the underlying service re-authorizes independently and logged
`AUTHORIZATION_DENIED`.

## Manual browser verification (headless Chrome via proxy, port 3100)

* All five roles sign in through the real Flask login + MFA forms and land on
  their Next.js workspace. Screenshots in `docs/screenshots/` (desktop + mobile).
* Anonymous access to a workspace page is redirected to the Flask login page.
* Khmer and English render correctly with the local Noto Sans Khmer font
  (`web/public/fonts/`, OFL license included).
* Mobile viewport (390×844): sidebar collapses to a drawer, no horizontal scroll.
* Downloads through the proxy, verified byte-for-byte:
  * report-card PDF — `application/pdf`, `%PDF-`, `private, no-store`;
  * CSV import template and timetable export — `text/csv` with UTF-8 BOM;
  * class report ZIP — `application/zip`, entries are valid PDFs.
* A parent/student cannot download another student's report (403).
* A Flask mutation form (`/parent-links/new`) is served through the proxy with
  its CSRF token; the same POST without a token is rejected (400).
* Logout through the proxy revokes the session; subsequent API calls return 403.

## Original backend integrity

No baseline from a prior agent existed, so this is a fresh before/after check
made during this work, not historical verification.

**Source check (the meaningful one): byte-identical.**
`integrity/sms_source_before.sha256` and `sms_source_after.sha256` each cover
all **303 original files** (every `.py`, template, CSS, JS, SQL, migration,
config and doc), excluding only volatile caches and the backend's own `.venv`.
`diff` is empty. Reproduce with `scripts/integrity.sh`.

**Correction to an earlier claim.** The first full manifest
(`sms_baseline_before.sha256`, 511 files) also hashed `__pycache__/*.pyc` and
tool caches that prior runs had left inside `SMS_Thesis_V2`. A first after-check
matched it exactly. But a later backend test run during the review fixes did
rewrite **41 of those pre-existing `.pyc` files** and add 4 new ones, because
pytest's assertion rewriting writes bytecode even when
`PYTHONDONTWRITEBYTECODE` is set in the parent shell. These are generated
caches, not source: no `.py` or any other original file changed, and the caches
were not deleted. So the full 511-file manifest no longer matches, and this
document no longer claims it does.

To stop this recurring, always run the backend suite with
`scripts/test_backend.sh`, which forces `python -B` (no bytecode) and disables
pytest's cache plugin.

## Fixes made after the security review

An independent review of the integration layer found four issues. All fixed and
re-tested:

| # | Issue | Fix |
|---|---|---|
| F1 | A parent with several children could download only the first child's report: the PDF route re-selects the child server-side and the link didn't name it. | `pdf_href` carries `?student_id=` for parents (a selector, not a grant — guardian authority is re-checked server-side). Test `test_parent_can_download_every_linked_child_report`; mutation-tested (403 without the fix). Forged `student_id` still 403. |
| F2 | `?page=²` passed `isdigit()` but crashed `int()` → 500. | `page_arg` requires ASCII digits → clean 400. Test added. |
| F3 | Next.js-rendered pages had no Content-Security-Policy. | CSP added in `next.config.ts` (`default-src 'self'`, `frame-ancestors 'none'`, `object-src 'none'`, …). Verified in Chrome: **no CSP violations**, styling intact. |
| F4 | API module docstring overstated that every endpoint audits. | Corrected: the three `metrics` endpoints return role-gated aggregate counts without a READ audit row. |

Also documented: production must reach Flask over HTTPS or behind a proxy that
sets `X-Forwarded-Proto` (`REQUIRE_HTTPS`).

Two more bugs surfaced during that browser check and were fixed:

* **Khmer font 500 on every Jinja page.** `frontend_app.py`'s static overlay
  called Flask's static view positionally; it is keyword-only, so
  `/static/fonts/NotoSansKhmer-*.ttf` returned 500 and the Jinja screens fell
  back to a system font. Fixed (`backend_static(filename=filename)`); now 200
  `font/ttf`.
* **Missing favicon (404).** Added `web/src/app/favicon.ico` in the palette.

Final browser check across the academic-admin pages: **CSP violations: none;
console errors: none.**

## The two seed blockers (fixed)

1. **"Submission requires a complete explicitly marked roster."** The old seed
   submitted an attendance session whose roster was not fully marked. The new
   `scripts/demo_seed.py` marks every enrolled student (deterministic synthetic
   pattern) before submitting, satisfying `sms_attendance_guard`.

2. **"Publication creator is no longer authorized."** Root cause: setting a
   user's password/MFA fires BEFORE triggers that increment `auth_version`
   server-side; SQLAlchemy did not see the new value, so the stamped
   `creator_auth_version` was stale. Fixed by `store.refresh()` after those
   writes. More fundamentally, the old seed hand-wrote `result_publications` and
   `term_results` rows, which the integrity triggers reject and which the brief
   forbids ("never directly fabricate published results"). The rewrite builds
   valid prerequisites (frozen policy, approved gradebooks, complete attendance)
   and then **drives the real publication through the HTTP routes** — login, MFA,
   preview, step-up, confirmation — so the backend's own rules decide the result.
   Re-running the seed is idempotent (no duplicate publications or sessions).

## A third bug found and fixed (AGY Jinja frontend)

`templates/_shell.html` iterated `group.items`, which Jinja resolves to the
dict's `.items` **method**, not the `"items"` key — a `TypeError` on every
authenticated page. Changed to `group['items']`. This is inside the authorized
`frontend/` tree, not the backend.

## Remaining limitations and risks

* **Not migrated by design:** authentication, all mutations and all sensitive
  confirmations stay on the original Flask forms (reached same-origin). They
  cannot move to Next.js without changing reviewed security configuration in
  `SMS_Thesis_V2`. This was the agreed hybrid approach.
* The previous Jinja frontend (`templates/`, `static/`) is intentionally kept as
  a working fallback until the migration is accepted. It is served by the same
  Flask app, so both frontends work.
* `run.py` is development-only (loopback, no debug). The later root
  `docker-compose.yml` includes Next.js, Flask, Nginx, and PostgreSQL; a live
  school deployment and restore drill remain unverified.
* The local database is a disposable cluster under `frontend/.runtime/`; it is
  not a production datastore and holds only synthetic data.
* macOS occupies port 3000 (AirPlay), so the app runs on 3100.
* The screenshots for this 2026-12-07 check were captured with a scratch
  `playwright-core` driving the installed Google Chrome. Playwright was added
  as a project dev dependency later.
