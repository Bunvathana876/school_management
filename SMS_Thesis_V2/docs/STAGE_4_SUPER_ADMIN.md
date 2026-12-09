# Stage 4 — Super-admin identity and security workspace

Implemented and locally verified on **03 December 2026**. This is a reviewable Stage 4 increment, not approval of the complete G1 gate, school policy or production deployment.

## Scope and permission decision

The user's prior explicit decision, **“Keep the architecture: super admin manages identity/security only (recommended)”**, remains authoritative. Consequently, the requested global grading thresholds, passing average, attendance threshold and term lock/unlock controls are **not implemented in this blueprint**. `/admin/super/settings` returns 403 for GET and CSRF-valid POST. Academic rules remain versioned policies governed by the academic-admin workflow; no policy, term, result or historical attendance row is changed. D-04, D-05 and the remaining D-08 decisions remain open.

Account identity remains separate from school profiles. The account list projects only linked Khmer/English names as minimal identity metadata permitted by ARCHITECTURE §6; it does not expose birth dates, profile contact details, guardian relationships, academic data or profiles without accounts. New accounts do not create or link school profiles. Codes and login identifiers remain immutable under the existing database guards. Role/status edits cannot convert a linked profile to an incompatible role.

The optional account email at creation becomes the existing normalized login identifier. It is not taken from a school profile, verified by email or sent a message. The administrator must attest that identity and role were verified, then deliver the temporary password privately through the school's approved procedure. This UI records an attestation; it does not establish or approve the still-pending school verification/delivery policy (D-07/D-12).

## Routes and confirmation contract

Every route in `app/blueprints/admin_super.py` has `@role_required('super_admin')`. The existing five gates, server-authoritative phases, CSRF and private response headers remain in effect. `/dashboard` now routes super admins to `/admin/super/dashboard`; the earlier `/super-admin/dashboard` path is superseded.

| Route | Behavior |
|---|---|
| GET `/admin/super/dashboard` | Identity/security navigation, no academic metrics |
| GET `/admin/super/users` | 25 accounts per page; literal substring search by user code or linked Khmer/English name; role and active/inactive filters |
| GET/POST `/admin/super/users/new` | Validate input and create an immutable proposed account action; no account created yet |
| GET/POST `/admin/super/users/<user_id>/edit` | Prepare a role/status change with an allowlisted reason and target security version |
| GET/POST `/admin/super/users/<user_id>/reset-password` | Prepare a password reset after identity-verification attestation; own account uses Change password |
| GET/POST `/admin/super/actions/<action_id>/confirm` | Actor-owned proposal; fresh step-up, explicit review checkbox, then atomic execution on POST |
| GET `/admin/super/audit-logs` | Read-only, redacted, 25 events per page; actor user code, action, target table and inclusive Phnom Penh date filters |
| GET/POST `/admin/super/settings` | Denied: academic controls are not a super-admin permission |

Preparation stores a ten-minute `AdminAction` and its audit event. The proposal contains only validated account inputs, actor ID/auth version, target ID/security version and timestamps. Database triggers prohibit changing its payload, owner, target, expiry or execution history. It can execute once. Preparation is bounded to 30 accepted proposals per actor per existing 15-minute throttle window.

The confirmation route uses `@step_up_required(action=ADMIN_ACTION, confirmation_post=True)`. This explicit opt-in is restricted to that endpoint and its `action_id`; its GET prepares proof for that same confirmation POST. All existing decorators retain their method-specific binding. Fresh password and a new TOTP establish a five-minute server proof for the exact proposal. Redirecting back only displays the proposal; there is no automatic POST replay. Submitted replacement role/status fields cannot alter the stored proposal. Another administrator, another proposal, an expired proof or an executed/expired proposal cannot reuse it.

`execute_admin_action()` rechecks live session, role, proof, actor ownership/version, proposal state, target version, role/profile compatibility and last-active-admin rules inside `authorized_transaction`. `expected_version` refers to `User.auth_version`, covering credential/role/status changes; ordinary MFA-counter and login-counter changes do not invalidate an otherwise current proposal. SQLAlchemy's separate row version still protects ORM writes. The existing transaction-wide PostgreSQL advisory lock precedes row locks and serializes allocation and last-admin checks. Database constraints independently preserve those invariants.

## Accounts and temporary credentials

Sequential codes share `ADM-001…` between both administrator roles and use `TCH-001…`, `PAR-001…` and `STU-YYYY-001…` for the other roles. Student years use Asia/Phnom_Penh. Width is at least three digits; inactive historical codes remain allocated. Allocation and insertion run under the same write lock and database uniqueness constraints.

Create/reset generates a random temporary password with 192 random bits plus characters satisfying the current strength rule. It is returned only in the successful no-store POST response, never a flash, cookie, URL, audit field or recoverable database column. The account stores its normal salted scrypt hash. `ActivationToken` records the SHA-256 credential digest, a fingerprint of that salted hash, purpose, user/issuer IDs, auth version, a 24-hour expiry and irreversible consumed/revoked timestamps. No plaintext credential is persisted.

Login atomically consumes a matching temporary credential once and issues a pending-password session. Exact expiry is denied. The account holder must replace it with a 15–256-character password before continuing; administrators must still complete MFA. If delivery or the pending session is lost, another verified reset is needed. Existing bootstrap/legacy passwords are not retroactively converted into expiring credentials.

Password reset preserves enrolled MFA, invalidates prior temporary credentials, revokes existing sessions, clears password lockout counters and forces a new password. It does not implement lost-authenticator recovery or bypass MFA. Role/status edits revoke sessions and outstanding temporary credentials. A role/status change cannot turn an expired, revoked or consumed temporary password into a regular reusable password: the salted-hash fingerprint still identifies its credential history.

Deactivation sets `is_active=False` and a UTC `deleted_at`; reactivation clears the marker. Both preserve profile, enrollment and audit history. Deactivating or demoting the last active super admin is denied, including competing requests. A permitted change to the acting admin signs that browser out after commit. No hard-delete route exists.

## Audit and privacy

`log_audit()` joins the account transaction; it never commits independently. `USER_CREATED`, `USER_UPDATED`, `USER_PASSWORD_RESET` and `ADMIN_ACTION_PREPARED` contain allowlisted metadata. Account before/after JSON includes code, role, active state, forced-password state and deletion timestamp, never credentials, contact email, names or MFA material. Directory/audit reads are themselves audited without recording search text.

The viewer escapes formatted before/after JSON and applies an additional read-time allowlist to historical records. Academic or unknown payloads are replaced with a redaction marker; nested/unknown identity fields are excluded. Only reviewed fixed identity/security reasons are displayed; unreviewed historical narratives and academic reasons are restricted. Raw source context, IP/UA fingerprints, credential digests and session tokens are not displayed. Runtime audit privileges remain append-only. The database owner remains trusted; this is not cryptographic tamper-proofing against the owner.

## Migration and local setup

Revision **0004** follows 0003 and adds `activation_tokens` and `admin_actions`, their indexes/checks, immutable-history triggers and explicit runtime grants. Earlier migration files are unchanged. No existing account, school profile or academic row is transformed. Runtime receives SELECT/INSERT/UPDATE on these two tables and USAGE/SELECT on their sequences, with no DELETE/TRUNCATE or direct trigger-function execution. `scripts/apply_runtime_grants.sql` includes the new reviewed table.

Use the existing owner-only Alembic process in [Stage 2](STAGE_2_MODELS.md), upgrade to head, then reapply runtime grants before serving traffic. Runtime configuration must still use `sms_app_user`; configure the external MFA key file as described in [Stage 3B](STAGE_3B_AUTHENTICATION.md). Authenticate through `/login` and `/dashboard`. No owner/production credentials were used for verification.

Empty upgrade/downgrade and populated earlier-version upgrades are tested. Downgrade refuses either new table containing history; use reviewed forward repair. It does not discard credential or confirmation records. Retention/maintenance of expired proposals and credential history remains an operator-policy review item, with no runtime deletion added.

No dependency pins changed. Templates use the existing local Bootstrap CSS. Licensed Noto Sans Khmer regular/bold fonts are packaged locally with the SIL OFL license, source URL and source SHA-256 in `app/static/fonts/SOURCE-NotoSansKhmer.txt`. Checkboxes use native rendering so the strict `img-src 'self'` policy does not block Bootstrap's embedded checkmark. No external CSS/font requests or relaxed CSP were introduced.

## Verification evidence

Environment: Python 3.12.12, PostgreSQL 18.7, macOS arm64. Test fixtures create their own socket-only cluster and use the restricted runtime role; no existing database, real child records, external messages or live deployment was involved.

```bash
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q --tb=short
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q tests/test_admin_super.py tests/test_migrations.py --tb=short
.venv/bin/python -m pip check
.venv/bin/python -m compileall -q app migrations tests
ruff check app/blueprints/admin_super.py app/forms/admin_super.py app/models/user.py app/models/__init__.py app/security/decorators.py app/security/step_up.py app/services/identity_service.py app/services/audit_service.py migrations/versions/0004_super_admin.py tests/test_admin_super.py tests/test_migrations.py tests/test_authentication.py
```

Observed full regression: **373 passed, zero skipped, 36.23 seconds** (338 baseline, 35 added cases). After review tightened normalized-email length and legacy-reason redaction, the affected administration/migration suite passed **46 tests in 13.94 seconds**. Dependency consistency, compilation and Ruff passed. Unsuccessful intermediate runs are not counted as acceptance.

| Requirement evidence | Verified behavior |
|---|---|
| FR-01,02,06 / AT-01,02,06; NFR-01,04,06 | All five role code prefixes, Phnom Penh year boundary, normalization/collision/length validation, one-use and exact-expiry credentials, concurrent single consumption, reset/MFA preservation, session revocation and no plaintext persistence |
| FR-03,04 / AT-03,04; NFR-02,03,12 | All wrong-role routes, pending MFA, missing CSRF, exact proposal proof, explicit confirmation, cross-owner/action denial, expiry/replay, stale target security version and denied academic settings |
| FR-01,06; NFR-06,12 | Concurrent unique code allocation, competing last-admin deactivations, soft disable/reactivate, incompatible profile-role denial, preserved school history |
| FR-05 / AT-05; NFR-04,05,12 | Secret exclusion from audits/cookies, academic/legacy payload redaction, local inclusive date boundaries, malformed filters, audit INSERT failure rolls back create/update/reset and temporary-credential consumption |
| NFR-05,06,11,14 | Runtime history immutability and delete denial, migration metadata parity, empty lifecycle, populated earlier-state preservation and populated downgrade refusal |
| FR-30 security-home slice; NFR-07,08 partial | Browser login/MFA, Khmer name search, account preparation → fresh password/TOTP → confirmation → one-time receipt → directory, filtered audit before/after, mobile/reflow and keyboard focus |

Browser inspection used connected Playwright after the Browser skill's required Node execution tool was found unavailable. A separate disposable PostgreSQL instance and random synthetic accounts supported the check. At 360px, 640px and 1280px, inspected account/audit layouts had no horizontal overflow; the local Khmer font loaded and synthetic names rendered. Keyboard Tab moved from actor to action with visible focus. The generated credential receipt was checked without recording its password in screenshots. The Bootstrap checkbox CSP issue was fixed and retested; the remaining unrelated browser resource issue is the existing missing `/favicon.ico` (404).

Visually reviewed evidence: [mobile users](evidence/stage4/users-mobile.png), [desktop confirmation](evidence/stage4/confirm-desktop.png), [desktop audit](evidence/stage4/audit-desktop.png), [mobile audit and focus](evidence/stage4/audit-mobile.png). All names and events are synthetic. No native-reader review, actual 200% browser zoom, full assistive-technology/contrast assessment, load benchmark or production HTTPS/proxy check was performed. Labels remain English; Khmer name display is not complete localization.

## Changed files and remaining review gate

Implementation: `blueprints/admin_super.py`, `forms/admin_super.py`, `services/identity_service.py`, `services/audit_service.py`, security decorators/step-up, user models/exports, migration 0004 and runtime grants; admin templates/CSS/fonts; administration/migration tests and the auth-router path expectation. Architecture, README, decision register, planning checkpoints and requirement traceability record the result. No dependency change, commit or deployment was made; this package has no initialized Git repository.

School verification/delivery and retention policy, lost-authenticator recovery, key custody/restore, proxy and shared-NAT throttle tuning, performance, native-reader/localized UX and full G1 approval remain pending. The global write lock is conservative and throughput is unmeasured. A browser may retain content already seen despite no-store; the application offers no credential redisplay/retrieval endpoint. Academic policy and term correction work belongs to a separately requested academic-admin stage. This increment ends at review and does not start the next stage.
