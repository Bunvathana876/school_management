# Stage 8A: pytest verification

This increment verifies the local thesis application on synthetic data. It adds no schema migration, dependency, official school policy or production endpoint. It does not change who is authorized to view or modify school records. A portal request that fails object authorization now follows the existing auditable denial path: the failed transaction rolls back before `AUTHORIZATION_DENIED` is recorded.

## Running it

Use the project's Python environment and PostgreSQL 18 binaries. The fixture creates a private socket-only PostgreSQL cluster, applies the real migrations, resets synthetic tables between integration fixtures, and shuts the cluster down. It does not use the existing school database or a supplied database URL.

```sh
export SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q tests/test_grading.py tests/test_schedule_conflicts.py tests/test_auth_zerotrust.py tests/test_idor_policies.py tests/test_grading_workflow.py tests/test_family_portal.py
```

Without the PostgreSQL binary setting, integration cases skip; that is not a database verification run.

## Coverage

| Area | Evidence and boundary |
|---|---|
| Fixtures | `tests/conftest.py`: disposable PostgreSQL, real Flask test client and shared synthetic account factory for all five roles. |
| Timetable (FR-17 / AT-17) | `tests/test_schedule_conflicts.py`: teacher, room and class collisions are rejected. Back-to-back 08:00–09:00 and 09:00–10:00 slots and different weekdays are accepted and persisted. |
| Grading (FR-26 / AT-26; FR-40 helper only) | `tests/test_grading.py` and `tests/test_grading_workflow.py`: exact Decimal assessment normalization, weighted term average, competition ranks with ties, A–F boundaries in the demonstration policy and standalone short-course pass/fail. The Khmer-program policy remains pending D-05; FR-40 does not gain a live course workflow. |
| Sessions and audit (FR-01–05; NFR-01–05) | `tests/test_auth_zerotrust.py`, `tests/test_authentication.py` and `tests/test_grading_workflow.py`: anonymous HTML requests to protected routes go to sign-in; an unverified admin stays in MFA; User-Agent mismatch revokes the session; a sensitive approval without a valid recent proof routes to step-up. Successful login, score override and denied-access audit events are checked. |
| Object access (FR-29, FR-32, FR-33) | `tests/test_idor_policies.py` and `tests/test_family_portal.py`: a teacher cannot open or submit another teacher's gradebook; unlinked parents receive 403 for grades and PDF; student profile policy denies an explicit other-student lookup in a test-only guarded route. The production overview has no student-ID route and continues to ignore a query-string override, showing only the signed-in student's profile. A direct other-student PDF returns 403. |

**Verified on macOS with PostgreSQL 18.7:** 695 passed in the full suite and 192 passed in the targeted suite. Neither run skipped tests.

Automated verification contributes to FR-42 but is not school UAT, approval of an official MoEYS grading scale, or production certification.
