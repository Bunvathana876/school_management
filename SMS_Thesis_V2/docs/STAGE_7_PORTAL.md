# Stage 7: Student and parent portal

## Scope and decisions

This increment implements the Stage 7 slice of FR-32 and FR-33 (AT-32 and AT-33), reusing FR-11 guardian authority, FR-22 finalized attendance, FR-27 publication, and FR-29 sample reports. NFR-02 and NFR-04 govern scope, NFR-05 audit and snapshot integrity, and NFR-07/08 bilingual presentation and responsive access. No migrations, new dependencies, permission broadening, school-policy approvals, or live deployment are part of this increment.

- The student comes from the authenticated account's linked `StudentProfile`, never the request or the login account's numeric ID. The architecture keeps account and profile identifiers separate.
- The existing `GuardianLink` is the architecture equivalent of `ParentStudent`. Only current verified, unrevoked links are displayed. An absent selection defaults to the first eligible child; a mismatched or unauthorized identifier returns 403. No link shows a safe empty state. The report view can retain authorized published records for an archived profile under the existing Stage 6C policy.
- Every family page enforces `can_user_view_student()` within a scoped transaction. Report downloads also validate the selected child and exact published result, and the Stage 6C renderer rechecks access before releasing bytes. Portal reads and PDF releases use the existing audit mechanisms. No draft grades appear.
- The below-80% warning is the requested demo threshold, not approved school policy (D-04). Published PDFs stay labeled Sample / Demonstration pending the school's report specimen and authorization (D-06). Guardian verification and publication policy decisions (D-07/D-15) are not changed.

## Routes

| GET route | Content |
|---|---|
| `/student/dashboard`, `/parent/dashboard`, `/portal/overview` | Profile card, active class, homeroom, finalized attendance, below-80% banner, latest published exam and term averages |
| `/portal/schedule` | Current school-local week, dated assignments and placements, Khmer/English subjects, teachers and rooms |
| `/portal/attendance` | Finalized subject-level attendance and term/status filters for absent, late and excused dates and remarks |
| `/portal/reports` | Current published snapshots, assessment scores, subject averages and class rank |
| `/portal/reports/<result_id>.pdf` | Authorized PDF attachment for the selected student |

The latest exam metric is total earned divided by total possible points for the most recent published monthly or semester exam date. It is not a substitute for the immutable published term average. Attendance uses the existing frozen term rules and finalized records. The weekly timetable does not add school holiday or calendar-editing functionality.

## Verification

Run from the project root with the PostgreSQL 18 binaries. The test fixture starts its own socket-only cluster with synthetic data and does not use an existing database.

```sh
SMS_TEST_PG_BIN=/path/to/postgresql18/bin .venv/bin/python -m pytest -q
SMS_TEST_PG_BIN=/path/to/postgresql18/bin .venv/bin/python -m pytest -q tests/test_family_portal.py tests/test_reports_localization.py tests/test_publication_revisions.py tests/test_idor_policies.py
```

**Results (PostgreSQL 18.7, macOS):** 664 passed in the full suite and 71 passed in the targeted suite, with zero skips in both. Chromium fit checks passed for all four views at 360 px and 1280 px. Ruff lint and formatting checks passed for the changed Python files.

Stage 7 tests cover account-derived student scope, unlinked parents, default and explicit child selection, direct PDF access, finalized attendance filters, the warning, and responsive layout. Existing publication tests cover revocation, draft handling, report privacy and rendering. School UAT, human Khmer-language review and formal accessibility acceptance are separate.
