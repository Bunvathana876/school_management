# Stage 6C — Publication snapshots and private sample reports

05 December 2026 · Technical increment implemented; school approval and full G4 acceptance remain pending.

## Scope and decisions

The user explicitly selected **“Include publication and snapshots”** and **“Sample reports; defer live short-course certificates.”** This authorizes the prerequisites for FR-27/29 and the requested bounded class ZIP portion of FR-39. FR-32/33 gain only authorized published-report lists/downloads; their broader attendance, schedule and family portal requirements remain incomplete. FR-03–05 retain action-bound step-up, object authorization and atomic audit. Verification also addresses NFR-02–07, NFR-11/12/14 and the report rendering portion of FR-35.

The earlier identity/security-only super-admin boundary remains in force. Only academic admins prepare or publish results. Teachers do not gain access to whole-student reports. Students see their own current published snapshots; parents see only students with a current verified, unrevoked guardian link. No school grading/report policy is approved by this implementation. The existing demonstration policy and local licensed Noto Sans Khmer fonts are reused, with no dependency additions.

All reports prominently say **Sample / Demonstration**. The short-course template is an offline specimen only: no new course enrollment schema, live certificate endpoint or inferred K–12 ranking/letter policy. Published corrections/republication, annual progression and independent second-reviewer approval remain deferred.

## Publication workflow

Academic administrator → **Publications** → ended K–12 term → complete preview → prepare exact proposal → password/TOTP step-up → review snapshot → explicitly confirm **Publish sample reports & lock term**.

Preparation requires an open, unpublished term with a compatible selected frozen demonstration policy. Every term gradebook must be approved. Every student in the term-end enrollment cohort must have complete resolved scores and finalized scheduled attendance, including prior sections in the term after a transfer. One incomplete cohort blocks the entire term. Cancelled lessons are excluded; zero held lessons produce N/A. Missing or draft historical lessons are never invented or treated as present. The earlier calendar/holiday-management and incomplete-draft recovery limitations still apply.

The preview uses the Stage 6B Decimal calculation and frozen coefficients, thresholds, pass rule and competition ranks. The full term result set is staged with a 10–500-character reason and optional homeroom remarks of at most 500 characters per student. The initiating academic admin supplies school-provided remarks; no teacher authorship/signature is fabricated. School name settings, identity, grade/class/stream, homeroom names, policy, attendance and assessment evidence are copied into snapshots. No download can expose a staged proposal.

The proposal belongs to its creator and authentication version, expires after 15 minutes, and cannot be edited. At most five live proposals per creator are allowed. Fresh proof binds the exact proposal ID and confirmation action. Publication rechecks current authorization, term version and a digest of all relevant source versions and calculated values. A changed source, even a value changed and reverted with a newer version, invalidates the review. Rendering/template fingerprint changes also require another preview.

Publication, current-term pointer, term lock and both audit events commit together under the existing PostgreSQL transaction lock. Audit failure rolls everything back. Concurrent confirmation of the same proposal is idempotent; a competing proposal cannot replace the current publication. This implementation permits **initial revision 1 only** and atomically changes `open → locked`. Locked source records and published snapshots cannot be changed through this workflow. Corrections after publication need a separately reviewed revision workflow; there is no unlock shortcut.

## Snapshot and PDF contract

`ResultPublication` holds context, source digest, expected term version, creator/auth version, expiry, request key, reason and publication metadata. `TermResult` stores each student's identity/attendance snapshots, final two-decimal average, letter, pass result, rank/cohort and remarks. `TermResultSubject` stores bilingual labels, coefficient, assessment evidence and a 20-decimal numeric projection. The canonical full-precision subject average is additionally retained as a bounded decimal string in the assessment snapshot and used for display/weighted display, avoiding a second-rounding error at a two-decimal boundary. Evidence includes original score, effective amendment, gradebook, assessment and enrollment identifiers/versions. Downloads never recalculate live grades or copy changed profile names into an issued report.

`pdf_service.py` renders only the fixed escaped Jinja templates. The K–12 sample includes school/year/term, bilingual identity and class, subject percentages/coefficients/weighted scores, term average/rank/letter/pass, attendance counts/rate/denominator, remarks and blank signature blocks. Issue dates use Asia/Phnom_Penh. Both regular and bold `Noto Sans Khmer` fonts are declared with `@font-face`; their existing license is retained under `app/static/fonts/`.

The renderer runs in a separate Python process without application, database or MFA environment secrets. Its WeasyPrint fetcher accepts only the two exact packaged `sms-font:///...` font resources, verifies their hashes, rejects symlinks and rejects all HTTP, data, arbitrary file and traversal URLs. No user-supplied template or public output path exists. No new remote stylesheet or CDN dependency is introduced.

A publication records template/calculation versions, a fingerprint of the renderer code/templates/fonts, and the WeasyPrint version. An unavailable or changed rendering contract fails closed instead of silently producing a different report from an old snapshot. This is not a promise of byte-identical output across native-library/platform upgrades. Archived renderer dispatch and reviewed upgrade/reissue behavior remain future work.

Authorization is checked before rendering and again inside a fresh transaction before release. A revoked guardian link, disabled account, expired session or changed current publication prevents release. Every included ZIP report is checked individually. Successful `REPORT_CARD_DOWNLOADED` events commit before bytes are returned and record `generated_for_release`, not a claim that the client received the file. Renderer/audit failures return no PDF. Download audit contains IDs/format/count, not full profiles, scores or secrets; existing super-admin academic audit redaction is retained.

## Routes and limits

All admin paths share `/admin/academic` and require an authenticated academic admin.

| Route | Behavior |
|---|---|
| GET `/publications` | K–12 publication directory |
| GET/POST `/terms/<term_id>/publication` | Validate and preview complete term; stage exact result set |
| GET/POST `/publications/<publication_id>/confirm` | Creator-owned, action-bound step-up; review and explicit publication |
| GET `/reports` | Current published report directory |
| GET `/reports/<result_id>.pdf` | Authorized individual snapshot PDF |
| GET `/classes/<section_id>/reports.zip` | Same-publication class ZIP with per-student authorization/audit |
| GET `/portal/reports` | Student self / verified parent's linked students only |
| GET `/portal/reports/<result_id>.pdf` | Current published family report, guarded by `can_user_view_student(..., resource='report')` |

All unsafe methods require CSRF and server validation. No GET publishes or changes academic state. Forms and snapshot text are escaped. PDF/ZIP responses use `private, no-store`, attachment filenames containing only generated IDs and `nosniff`. Bytes stay in memory; there are no publicly served report files. ZIP is the implemented bulk option; merged PDF is not included.

Limits: 366-day term, 1–100 sections, complete cohort of 1–500 students, 100,000 source-version entries, 1–50 subjects per report, at most 100 assessments per subject. Database JSON limits are 32 KiB context, 8 KiB identity, 128 KiB attendance and 64 KiB per subject evidence. Existing form/request bounds also apply. Publication directory shows the latest 100 terms; the report directory refuses more than 500 records. Larger catalogs need a later filtered/paginated view.

One PDF is limited to 256 KiB HTML, 8 pages, 8 MiB output and 15 seconds. Class ZIP is limited to 30 reports, 32 MiB aggregate/output and 60 seconds rendering; larger classes can use individual downloads. Linux worker resource limits are 1.5 GiB address space, 10 CPU seconds and 8 MiB file output, with core dumps disabled. macOS does not accept the attempted memory resource limits, so the parent checks RSS approximately every 0.1 seconds and terminates above 512 MiB. This polling limit is not a hard allocation cap. Linux native rendering/container limits were not executed in this macOS verification.

## Migration and operation

Revision **0010** follows 0009, adding the three publication/result tables and indexed `Term.current_publication_id` FK. Immutable snapshot tables grant runtime SELECT/INSERT only. Published proposals, complete-cohort/subject/score/attendance requirements, lineage, frozen-policy coefficients and locked matching term pointers have PostgreSQL guards. A deferred constraint requires publication and pointer to commit together. New trigger functions deny direct PUBLIC/runtime execution. Runtime has no DELETE/TRUNCATE or snapshot UPDATE privileges; audit restrictions remain unchanged.

The schema SQL is a frozen migration artifact, not a runtime import of future model definitions. Empty upgrade/downgrade and schema parity were tested. Downgrade refuses any publication proposal/history, including staged rows; retained history requires reviewed forward repair. Earlier migration files and dependencies were not changed. The existing role grant script already names the snapshot tables and preserves their restrictions.

Drain workers/read transactions and use the established separate owner migration process:

```bash
# Supply SMS_MIGRATION_DATABASE_URL only to the owner migration process.
# Runtime DATABASE_URL must remain sms_app_user.
.venv/bin/flask --app run db upgrade
```

No existing external database was migrated. All migrations here ran in disposable synthetic test clusters. Expired proposals remain immutable history; their retention/purge policy needs D-07/D-15 review. There is no background deletion job. No real child data, credential export, commit or deployment accompanies this increment.

## Executed verification

Python 3.12.12, PostgreSQL 18.7, pinned WeasyPrint 70, macOS ARM64. Tests use socket-only disposable PostgreSQL clusters with actual migration-owner and restricted runtime roles, not SQLite.

- Migration/grading/attendance regression after schema fixes: **110 passed, 48.66s**.
- Full regression before the final additional renderer/precision tests and presentation refinements: **646 passed, zero skipped, 152.18s**.
- Final focused publication/report/migration/IDOR run: **81 passed, zero skipped, 30.28s**, including **46 new publication/report cases**. The final two display substitutions and overflow wording received a separate focused recheck recorded in the results file.
- Scoped Ruff and formatting, compileall and dependency consistency are recorded in [exact results and file inventory](evidence/stage6c/test-results.txt). No repository-wide lint, coverage percentage, production load or complete release-gate claim is made.

```bash
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q --tb=short -o faulthandler_timeout=60
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q tests/test_publication_revisions.py tests/test_reports_localization.py tests/test_migrations.py tests/test_idor_policies.py --tb=short -o faulthandler_timeout=60
.venv/bin/python -m compileall -q app migrations tests
.venv/bin/python -m pip check
```

Coverage includes complete and incomplete whole-term publication, draft denial, source changes and expiry, exact creator/role/CSRF checks, concurrent idempotent confirmation, staging/publication/download audit rollback, real runtime immutable-table privileges and populated downgrade refusal. Report cases include self/guardian/foreign IDs, revoked links and accounts/expiry during rendering, unchanged historical identity after archival, ZIP scope/size/filenames, blocked URL schemes/traversal, missing/symlink fonts, input/page/time/failure bounds, isolated environment, full-precision rounding, invalid exact snapshots and changed rendering fingerprints.

Synthetic browser checks exercised admin sign-in/MFA, preview, fresh proof, exact confirmation, publication and individual/ZIP download; parent sign-in, linked report visibility and PDF download. At 360px, admin and family report pages fit the viewport with 44px download controls. Keyboard review found and fixed an invisible focus indicator; a 3px visible outline was then verified. The connected Playwright fallback was used after the Browser skill's execution tool was unavailable. Expected favicon 404 and an autocomplete advisory were observed. Temporary preview apps, accounts/keys and test clusters were cleaned up.

Both final sample PDFs were regenerated from synthetic fixtures and rendered with local macOS PDFKit for visual inspection. Each is one page; no clipped tables, blank second page or displaced footer was observed. The K–12 fixture includes complex Khmer vowels/subscripts and Khmer numerals (`សុភ័ក្រ្ត ស្រីពេជ្រ ១២៣`). Visual inspection is technical evidence only: native Khmer reader/terminology review is still required. PDFKit text extraction did not perfectly reconstruct every Khmer cluster; accessible text/copy behavior is not certified. School specimens/signature policy, full translation, screen-reader/contrast/200%-zoom acceptance and deployment/restore evidence remain pending.

Synthetic artifacts:

- [K–12 sample PDF](evidence/stage6c/sample-k12.pdf) · [rendered page](evidence/stage6c/sample-k12.png) · [class ZIP](evidence/stage6c/sample-class.zip)
- [Short-course layout PDF](evidence/stage6c/sample-short.pdf) · [rendered page](evidence/stage6c/sample-short.png)
- [Publication preview](evidence/stage6c/publication-preview.png) · [exact confirmation](evidence/stage6c/publication-confirm.png)
- [Admin mobile reports](evidence/stage6c/admin-reports-mobile.png) · [family mobile report and focus](evidence/stage6c/family-mobile.png)

This increment ends at the requested review gate. D-05/D-06/D-08/D-15 and full G4 acceptance are not approved by synthetic tests or sample publication.
