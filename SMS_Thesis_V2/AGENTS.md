# Instructions for the coding agent

## Sources of truth
- Read `README.md` and `docs/11_DECISIONS_REFERENCES.md` first. The baseline is proposed until approved. Never treat unresolved rules as official policy.
- `docs/02_SRS.md` defines requirement IDs; `03_BUSINESS_PROCESSES.md` defines approved/proposed business behavior; `04_SYSTEM_DESIGN.md` defines architecture and data contracts. `06_PRODUCT_BACKLOG.md`, `07_SPRINT_PLAN.md`, and `08_AI_AGENT_BUILD_PLAYBOOK_V2.md` govern sequencing. If inconsistent, report the conflict and propose a decision; do not invent a resolution silently.
- `reference/original_playbook.txt` is historical, not the current specification.

## Implementation contract
1. Before editing, summarize affected FR/NFR IDs, decisions, files, migration effects, security boundaries, and test plan. Do not implement beyond the requested prompt.
2. Keep modular Flask application factory, Blueprint routes, SQLAlchemy ORM, service-layer transactions, PostgreSQL constraints and Alembic migrations. Separate login accounts from school profiles. Use Python Decimal and explicit rounding; timezone-aware UTC timestamps and Asia/Phnom_Penh business dates.
3. Deny access by default; enforce authorization on server-side queries and each object including PDFs, exports and mutations. A hidden button is not security. Default to no student data until identity and policy layers are tested. All unsafe methods use CSRF, forms use server validation, and user inputs are escaped.
4. No real child data, secrets, hardcoded passwords, plaintext MFA secrets or credential exports. Never include secrets in audit payloads. Audit writes and domain writes share the same transaction; rollback both on failure. Restrict runtime privileges and test actual PostgreSQL behavior.
5. Do not change frozen grading rules, published results, historical attendance or role permissions silently. Corrections must create traceable revisions. Do not introduce optional modules or major dependencies without approval. Use tested compatible, pinned dependencies, not blindly the latest versions.
6. Write and run tests for success, failure, boundary values, unauthorized access, concurrent writes, and historical integrity. Do not claim unrun tests passed. PostgreSQL-specific checks must run against PostgreSQL, not just SQLite.
7. Update docs, migrations, traceability and test results; report files changed, test commands/results, remaining risks and manual verification. Never commit unless explicitly authorized, and never deploy live or use production credentials without approval.

## Definition of done
Requirement acceptance criteria met; code reviewed; migrations tested; role/object access verified; audit redaction and transaction behavior verified; Khmer and mobile behavior checked where applicable; no unresolved critical/high security defect; automated and manual evidence recorded; no unapproved scope changes. A prompt ends at a review gate, not an automatic next prompt.
