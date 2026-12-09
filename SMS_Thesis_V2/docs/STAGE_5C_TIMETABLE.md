# Stage 5C — Timetable engine and weekly views

04 December 2026 · Implemented technical increment; school acceptance remains pending.

## Scope and retained decisions

This increment implements FR-17 (AT-17), a prerequisite creation/listing slice of FR-14, and the FR-03–05 authorization/audit boundaries. Supporting checks address NFR-03–07, NFR-11/12/14. The user's instruction to follow ARCHITECTURE.md retains global resource conflicts across overlapping actual dates, independent school profiles, academic-admin-only management and preserved history. It does not approve unresolved D-03/D-10 school calendars, complete G2/G3, or live use. No dependencies changed.

The requested same-term check would miss a shared teacher/room across calendars; the implementation follows ARCHITECTURE §8.2 and FR-17 and deliberately has **no term filter** on conflicts. The existing K–12 schema separately forbids overlapping K–12 terms. Short-course slots/enrollment, calendar events/cancellations (FR-16), the teacher portal (FR-18), and broader assignment ending/reassignment are deferred. The teacher view here is an academic administrator's view.

## Workflow and API

Academic administrator → **Timetable** → **Teaching assignments** → explicitly assign an active teacher profile to a matching class curriculum subject and future date interval → **Add lesson** → choose room, weekday, local times and effective dates. The assignment confirmation records responsibility/access attestation. A profile may exist without a login; if linked, its account must be an active teacher. Duplicate primary section/subject assignments during intersecting dates are rejected, including historical assignments.

`validate_timetable_slot(term_id, class_section_id, subject_id, teacher_id, classroom_id, day_of_week, start_time, end_time, exclude_slot_id=None, *, start_date=None, end_exclusive=None)` returns descriptive errors or `[]`. It requires a full academic-admin session. `teacher_id` identifies **TeacherProfile**, not User; `subject_id` identifies Subject. Optional dates default only when exactly one active teaching assignment supplies an unambiguous interval. Dates use `[start_date, end_exclusive)`; form last dates are inclusive. Weekdays use Monday=0 through Sunday=6. Times are timezone-naive school wall times, interpreted in Asia/Phnom_Penh; no overnight lessons.

Validation checks editable term/year, active K–12 class/curriculum/grade, eligible subject and teacher, assignment coverage, active room capacity at least the class maximum, valid dates/times/weekday and at least one occurrence. A conflict needs all of: same weekday, shared teacher/room/section, `start < other.end AND end > other.start`, and a shared actual weekday in the intersecting date interval. Adjacent intervals, disjoint dates and an intersection containing no shared weekday are accepted. Messages name the conflict types, class, subject, teacher, room, local time, first conflicting date and term. Candidate searches exceeding 100 records fail closed rather than announce availability.

Local JavaScript provides debounced live feedback through the same CSRF-protected editor endpoint. **Check conflicts** also works without JavaScript. A preview reserves nothing; Save repeats every check inside the authorized transaction. The existing PostgreSQL `sms:domain-write` lock serializes concurrent writes before final validation, with database triggers enforcing resource/history constraints. No process-local mutex is used.

### Future changes and removal

New assignments and new/revised lessons start **after today in Phnom Penh**. This conservative boundary prevents rewriting any occurrence on the current day. An edit keeps the assignment and original final date, closes the original interval at the selected future date, and creates a linked `replaces_slot_id` version. Earlier occurrences remain on the original slot. Changing teacher/subject needs separately reviewed dated assignment lifecycle work; this form cannot rewrite that responsibility.

**End future lessons** replaces physical deletion. It requires an effective date and explicit confirmation. A partially used slot retains its earlier active interval; a wholly unused future slot becomes `retired`. Retired slots cannot acquire attendance or be resurrected. No attendance session may be excluded by a cut, and existing attendance/marks are untouched. Expected versions and one-successor uniqueness reject stale/concurrent edits. Domain changes and allowlisted CREATE/UPDATE audits commit together; failed validation or audit rolls everything back. Locked terms have no bypass or correction workflow in this increment.

### Views, print and export

Class/teacher selectors and a week date produce a Monday–Sunday grid with actual dated occurrences. Historical prefixes remain visible. Display/export is capped at 500 weekly slots; editor reference lists are bounded at 1,000. Large-school search/pagination beyond these limits remains future work. Mobile uses horizontal scrolling within the timetable, with a visible instruction.

Print opens an authorized, audited HTML view with A4 landscape CSS and local Khmer fonts. The browser's print dialog can save a PDF. There is no server PDF generation endpoint. CSV is an actual attachment with UTF-8 BOM, proper quoting and formula-safe cells. Fields are occurrence date/day/time, class code/Khmer name, subject code/Khmer/English names, teacher profile code/Khmer name, room and term code. Contacts, login identifiers, credentials and student rosters are excluded. View, print and CSV reads are audited before release and use existing no-store headers. An unavailable required audit denies release. The UI explicitly says to confirm holidays and one-off cancellations separately.

| Routes under `/admin/academic` | Behavior |
|---|---|
| GET `/assignments`; GET/POST `/assignments/new` | Paginated assignment directory and explicit future responsibility creation |
| GET/POST `/timetable/new` | Validate/check/create weekly recurrence |
| GET/POST `/timetable/<slot_id>/edit` | Version-checked future replacement |
| GET/POST `/timetable/<slot_id>/end` | Confirmed future ending, no physical deletion |
| GET `/timetable` | Class/teacher weekly grid |
| GET `/timetable/print` | Audited print view |
| GET `/timetable/export.csv` | Audited bounded CSV |

All routes require `academic_admin`; super admins retain their selected identity/security-only boundary. Slot routes declare object guards and services reauthorize current state inside their transaction. Query-supplied class/teacher IDs are validated and loaded in that authorized service. Ordinary timetable management does not require step-up under the current permission matrix; no sensitive historical correction is exposed. CSP permits only local scripts/connects on editor/print endpoints; no inline script or third-party asset is introduced. Feedback uses text nodes, and templates escape school names.

## Migration and operation

Revision **0007** follows 0006. It adds a nullable self-FK and unique index for `TimetableSlot.replaces_slot_id`, replaces the slot guard, and adds assignment-eligibility and retired-slot attendance guards. No tables, runtime grants, dependency pins, prior migrations, enrollment/score data or role permissions change. Audit allowlists add reviewed assignment/slot fields; naive lesson times serialize as ISO strings, while timezone-bearing time values are rejected.

With workers drained, use the established separate migration-owner environment:

```bash
# SMS_MIGRATION_DATABASE_URL belongs only to the migration process.
# The application DATABASE_URL must still identify sms_app_user.
.venv/bin/flask --app run db upgrade
```

Upgrade locks the slot table and refuses legacy retired slots that have past dates or attendance: those need reviewed repair before their meaning can become “unused future recurrence.” Downgrade refuses linked revisions or any retired slots rather than discarding their history. Empty/unrevised downgrade restores the original immutable 0001 slot-guard asset. Use forward repair for populated revision history. Trigger functions remain non-executable by PUBLIC/runtime; runtime historical DELETE/TRUNCATE and audit UPDATE/DELETE remain denied. This increment did not migrate an external database.

## Executed verification

Full suite: **518 passed, zero skipped, 77.52 seconds**, Python 3.12.12 / PostgreSQL 18.7 in a disposable socket-only cluster with the restricted runtime role. The new schedule test module contributes 45 cases. After final template/CSS refinements, the focused schedule/migration rerun passed **60 tests, zero skipped, in 17.29 seconds**. Commands:

```bash
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q --tb=short -o faulthandler_timeout=60
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q tests/test_schedule_conflicts.py tests/test_migrations.py --tb=short -o faulthandler_timeout=60
.venv/bin/python -m compileall -q app migrations tests
.venv/bin/python -m pip check
ruff check app/__init__.py app/models/scheduling.py app/services/audit_service.py app/services/schedule_service.py app/forms/schedule.py app/blueprints/admin_academic.py migrations/versions/0007_schedule_revisions.py tests/test_schedule_conflicts.py
```

Coverage includes all three conflict types/descriptions; adjacency, disjoint dates and actual-weekday boundaries; bad IDs/date/time/weekday; locked/inactive objects and room capacity; CSRF and non-mutating advisory feedback; every other role including super admin; missing/oversized scopes; concurrent conflicting creates and stale revisions; explicit assignment creation and primary overlap; future ending/replacement/reuse; original attendance/mark integrity; database recurrence immutability and retired resurrection denial; audit rollback/redaction/time serialization; CSV formula safety and HTML escaping; print/export failure when audit is unavailable; migration parity, downgrade/upgrade and populated-history refusal.

The cross-term regression temporarily relaxes the K–12 term exclusion constraint **only in its disposable owner-controlled test fixture**, creates an overlapping calendar and tests both the service and PostgreSQL resource guard. It then removes synthetic rows and restores the exact original constraint. This proves the global query without claiming overlapping K–12 calendars are supported by the current application. The historical test uses a held occurrence before the actual business date; no future attendance is fabricated. Its baseline synthetic academic fixtures are dated 2026 and will need renewal as that school calendar expires.

Scoped Ruff, compileall and dependency checks passed. The existing broader Ruff findings documented in Stage 5B are outside this increment; no repository-wide lint or branch-coverage percentage is claimed.

Synthetic browser checks used connected Playwright because the Browser skill's required execution tool was unavailable. Verified login/MFA, explicit assignment creation, successful add, automatic three-resource conflict feedback, future edit, class/teacher filters, end confirmation, real CSV download and actual Chromium PDF generation. A lesson changed from 10:00–11:00 to 11:00–12:00 effective 14 December; the 7 December week retained the original time. Ending from 21 December removed later occurrences while retaining 14 December. No duplicate was saved. Screenshots were inspected at 1440px desktop and 390px mobile; mobile document width remained 390px. The seven-day print view and rasterized PDF were inspected for Khmer glyphs and hidden editing controls. Native Khmer review, physical printer testing, dense multi-page timetables and full accessibility acceptance remain pending.

Evidence: [desktop week](evidence/stage5c/stage5c-week-desktop.png), [mobile teacher week](evidence/stage5c/stage5c-week-mobile.png), [live conflict](evidence/stage5c/stage5c-conflict-mobile.png), [print view](evidence/stage5c/stage5c-print.png), [synthetic browser PDF](evidence/stage5c/stage5c-print.pdf), [downloaded teacher CSV](evidence/stage5c/stage5c-teacher.csv).

## Files and review boundary

New files: schedule service/forms, migration 0007 and SQL guards, assignment/editor/end/week/print templates, local schedule JS/CSS, scheduling tests and this evidence report. Integration changes: academic blueprint/navigation, slot model, audit serialization/allowlists, endpoint CSP, architecture/design/decision/planning/traceability documents. No commit, deployment, external messages or real child data.

The increment stops at technical review. School calendar policy, native-reader review, independent security review and production-scale load remain open; conservative global write serialization is retained. FR-16, FR-18, full assignment lifecycle and complete G2/G3 are not marked complete.

Final checks: local documentation links/code fences, all 42 requirement IDs and traceability evidence paths validated. [Captured pytest output](evidence/stage5c/test-results.txt) preserves the full and focused results. The loopback preview and its own PostgreSQL process stopped; its cluster, temporary key directory and credential file were removed, and the browser was closed. Only synthetic evidence and fixtures remain.
