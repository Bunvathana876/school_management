# Starter verification record
**Date:** 02 December 2026 • **Scope:** starter domain spike and static wireframe only.

## Automated unit tests (executed)
Command: `python -m pytest -q` from the repository root.
Observed: **67 passed, 1 skipped**. The skipped collection is `tests/test_app.py` (two Flask tests defined there were not executed because Flask is not installed in the available execution environment). Domain tests cover overlap/adjacency, same-weekday occurrence over effective ranges, three resource conflict types, attendance/zero denominator, excused rules, normalized subject score, weighted term average, invalid/missing values, letter grade boundaries and competition ties. The values in these tests are synthetic, not approved school policy. Reinstall requirements and run all tests locally before starting Sprint 2. This is not evidence of implemented database concurrency, security, authentication, or application workflow acceptance.

## Wireframe browser smoke (executed)
Chromium through Playwright, loaded self-contained HTML via `set_content` because this environment blocks local `file://` navigation. Verified 31 role/page combinations across five roles, headings present, attendance default unmarked and disabled submit, mark-all/individual choice/submit mock behavior, parent child selection and scoped example schedule, published result example, login preview, 390px mobile attendance no document-level horizontal overflow, and no JavaScript page errors. Reviewed desktop academic overview and mobile attendance screenshots. Smoke passed. This is not a full accessibility, localization, security or functional application test. All data/actions in prototype are synthetic/mocked.

## Not executed
Flask application tests; PostgreSQL migrations/transactions/constraints and real concurrency; authentication/MFA/authorization/CSRF/audit; PDF Khmer report generation; performance/restore; school user acceptance and all full acceptance requirements. See the planned test register in `docs/09_DEVELOPMENT_TESTING.md`.
