# Stage 3A — Guard, decorators, ABAC and audit

**Implemented for synthetic verification, 03 December 2026 (Asia/Phnom_Penh).** This increment implements the five-gate security infrastructure and its tests. It does not ship login, password reset, MFA enrollment/verification, step-up proof forms, academic routes, reports or portals. The only shipped public handlers remain health and packaged CSS/JS/fonts.

## Scope decisions

The user explicitly answered **“Keep the architecture: super admin manages identity/security only (recommended)”** when the Stage 3A student-access list conflicted with ARCHITECTURE.md §6. Super admin therefore has no academic bypass. D-08's wider school permission review and D-12's operational policy approval remain pending.

The request also used simplified examples that conflict with the architecture's five gates and the repository transaction contract. The implementation follows the architecture:

| Simplified example | Implemented contract |
|---|---|
| Audit helper commits mutations itself | `log_audit(actor_id, action, target_table, target_id, old_data=None, new_data=None, ...)` appends to the caller's transaction. The service commits once; any failure rolls back domain and audit together. |
| All denied audits use the domain transaction | `record_security_event()` commits a separate, redacted denial event after/before domain work, so a failed domain transaction does not erase the denial. Session invalidation and challenge changes use an append helper in their own shared audit transaction. |
| Store raw User-Agent | Automatically capture canonical `request.remote_addr` and a keyed User-Agent fingerprint in `source_context`; never record the raw header, URL query or credentials. Forwarded headers are not trusted. |
| MFA verify is anonymous/public | MFA setup/verify is restricted to the pending-MFA server phase. Pending identities cannot access academic routes or become Flask-Login's authenticated current user. |
| Cookie flags/timestamps establish MFA, activity or step-up | An opaque random token identifies a server `AuthSession`; only its digest is stored in PostgreSQL. Cookie user IDs, roles, MFA flags, bound-UA values and timestamps have no authority. |
| Save `request.full_path` and redirect an unsafe action | Store a server-derived confirmation endpoint/route identifiers, never the query/body. Only safe HTML GET/HEAD may redirect; unsafe/API requests are denied and must be explicitly submitted again. |
| ParentStudent or any teacher ever linked to a class | Independent profiles, current verified GuardianLink, and dated TeachingAssignment/Enrollment relationships; narrow resource and field scopes. |
| An assessment/slot ID alone authorizes mutation | Missing required date/gradebook/student/enrollment context returns False. Explicit `action="view"` performs a read-only ownership check. |

## Files and migration

- `app/security/decorators.py`: reviewed public/pending/full declarations, `role_required`, `step_up_required`, and object preflight metadata.
- `app/security/session_guard.py`: request classification, phase/role/object checks, safe auth navigation, durable denial auditing and foreground activity handling.
- `app/security/sessions.py`: opaque-token lookup, server timeouts/revocation, Flask-Login adapter and `authorized_transaction()` for locked service reauthorization.
- `app/security/step_up.py`: server proof freshness/action checks and bounded confirmation challenges.
- `app/security/policies.py`: the three requested helpers, scoped student collection query and explicit field/date/state restrictions.
- `app/services/audit_service.py`: requested audit API, JSON conversion, reviewed field/action allowlists, automatic request metadata and shared PostgreSQL denial rate limiting. Stage 2 bootstrap now calls `append_audit()` explicitly; its credentials/data and idempotent behavior are preserved.
- `app/models/user.py`, model exports and `audit.py`: `AuthSession` plus an action/time index for bounded security-event queries. The registry now contains 27 models.
- `app/extensions.py`, factory/config and `errors/503.html`: connect verified identity to Flask-Login, run HTTPS then CSRF before session checks, and return a generic unavailable response on required database/audit failures.
- `migrations/versions/0002_server_sessions.py`: additive schema/index/trigger migration. Revision 0001 and its immutable SQL assets are unchanged.
- Security/IDOR/audit tests, migration/foundation test updates, architecture and traceability record the increment.

Migration `0002` adds only the session table, lookup index and session/auth-version triggers. Runtime receives SELECT/INSERT/UPDATE on sessions and USAGE/SELECT on its identity sequence; DELETE/TRUNCATE and trigger-function EXECUTE remain denied. Session identity, authentication phase, original proof/expiry and UA binding cannot be rewritten; a transition requires revocation and a new token record. Revoked rows cannot revive. Password/role/active-state changes already incremented auth_version; the new trigger also covers forced-password and MFA configuration changes.

The eight-hour deadline is anchored to original password verification. A rotated token may have a later `issued_at` but must retain that verification time and absolute deadline; rotation cannot extend authentication indefinitely. Stage 3B must perform credential verification, secure token issuance and revocation/rotation atomically. This stage exposes no issuance API or CLI.

Apply using the separate owner process described in [Stage 2 setup](STAGE_2_MODELS.md):

```bash
source .venv/bin/activate
# Protected operator process only; URL has no embedded password:
export SMS_MIGRATION_DATABASE_URL='postgresql+psycopg2://sms_owner@127.0.0.1/sms'
flask --app 'app:create_app' db upgrade
unset SMS_MIGRATION_DATABASE_URL
```

The runtime DATABASE_URL remains sms_app_user. No owner connection is used by request handlers. Upgrade from a populated 0001 database is tested to preserve seed credentials and audit records. Downgrade to 0001 refuses any persisted session row, including revoked history; use a reviewed forward repair. Tests reset only their own disposable cluster.

## Five-gate behavior

1. **Transport and CSRF:** production HTTPS/host/cookie constraints remain. CSRF runs before identity for all configured unsafe methods, including future public/pending auth handlers. Oversized User-Agent headers are rejected. Unknown routes retain generic 404/405 behavior.
2. **Server session:** the guard resolves `sms_session_token` to its SHA-256 digest, rechecks the active account and auth_version, password requirement, MFA requirement, phase, UA fingerprint and server timestamps. Idle expiration is `elapsed >= 20 minutes`; absolute expiration is `now >= deadline`, bounded by eight hours. Future timestamps fail closed. A User-Agent mismatch retains the requested `SESSION_HIJACK_DETECTED` event name but means a risk signal, not proven hijacking. Revocation and its bounded event share a transaction; on audit failure both roll back, the browser cookie is cleared and access is denied with 503.
3. **RBAC:** only declared `role_required(...)` routes permit a full session. The role comes from the database. Unknown roles, missing declarations and forged cookie flags cannot open a route. Super admin never inherits academic-admin authority.
4. **Step-up:** maximum age defaults to 300 seconds; equality or a future timestamp is invalid. Proof is attached to the server session and a digest of the server action, endpoint, method and route object identifiers. Administrator proof additionally needs server MFA verification at/after that proof. A safe, declared GET confirmation endpoint is required; a POST-only action must name one. No automatic POST replay or stored form payload exists. `session['step_up_next']` is a server-generated display hint only; a future verifier must use the stored server endpoint/args instead.
5. **ABAC and audit:** object preflight precedes the step-up challenge regardless of decorator order. Protected routes with route parameters require an explicit object policy. Collection queries are scoped and projected before count/pagination; `student_scope()` returns permitted columns via `execute(...).mappings()`, so teacher roster queries do not fetch DOB or other unapproved fields. Mutating services use `authorized_transaction()` to recheck current session, role, exact objects and optional step-up under the existing shared transaction lock, then write domain and audit together. A decorator alone is not final mutation authorization.

Only `health`, `auth.login`, `auth.reset_password` and packaged static resources may be public. A public marker on another endpoint, including `auth.mfa_verify`, is denied. `auth_phase_required(...)` restricts the named password/MFA/logout/step-up handlers to their reviewed phases. `current_user` is authenticated only after a full server session is verified. Pending handlers must use the guard's `g.sms_identity` for their own restricted identity operations.

No actual auth Blueprint handlers are present yet. If the required destination is absent or misclassified, the guard returns 403 rather than raising BuildError or looping. Validly registered handlers receive redirects only for safe HTML navigation; JSON and unsafe requests get explicit denials. Missing database/audit support returns a generic 503 with no SQL details.

Foreground role routes touch server activity after successful gate checks. Background polling must declare `@role_required(..., touch_activity=False)`; tests show such polling does not extend idle expiry. Public/static requests and pending-route navigation do not refresh the full-session idle clock. All session writes follow the existing Stage 2 domain advisory lock before row locks. Reads/writes are verified at READ COMMITTED; fine-grained locking and performance tuning remain future reviewed work.

## ABAC usage and boundaries

```python
# Caller identity is server-derived, never a submitted user ID/role.
can_user_view_student(actor, student_id, resource="roster",
                      business_date=school_date,
                      fields={"student_code", "full_name_kh", "full_name_en"})

can_teacher_manage_slot(actor, slot_id, session_date=school_date,
                        action="mark_attendance")

can_teacher_grade_assessment(actor, assessment_id, action="grade",
                             gradebook_id=book_id, student_id=student_id,
                             enrollment_id=enrollment_id,
                             expected_version=existing_score_version)
```

The student helper defaults to profile access: academic admin, the active linked student, or an active verified guardian. Teacher access needs explicit roster/schedule scope and exposes only the named minimal roster fields. The dated assignment establishes roster authority, independent of whether a weekly slot has been scheduled yet. Super admin, unrelated users and unsupported resources are denied. Report and published-result access require future publication objects/state; a student ID alone grants no report permission.

Slot mutation checks require an owned active assignment, matching curriculum/section, an explicit nonfuture weekday occurrence, an open term and an existing draft attendance session. The selected frozen policy supplies the edit window; the exact end boundary is denied. This helper does not create sessions or authorize calendar cancellations. Those workflows remain deferred.

Score mutation checks require an owned assignment at the assessment date, selected frozen policy/offering, open term, draft gradebook and matching dated student enrollment. Existing scores additionally require the correct expected version and original gradebook/enrollment identity. Historical enrollment status alone does not erase dated eligibility. Teacher schedule/assessment viewing uses explicit `action="view"`; view permission must never be reused for mutation.

Policies re-read database state with refreshed ORM objects so cached roles, guardian links, locked terms, cancelled sessions and score versions cannot silently preserve permission. They are ABAC helpers, not independent authentication or completed business services. Routes must pass server-derived actors and authorize every nested object; services must repeat these checks in their write transaction. Do not select all students and filter in Python.

## Audit contract

`log_audit` accepts the requested positional names and optional `session=`, `reason=` and `request_id=`. The default session is Flask-SQLAlchemy's current session; it never commits. Reviewed domain actions are CREATE, UPDATE, DEACTIVATE and READ; security events have a separate allowlist. Unknown tables/fields/actions fail closed. Dates become ISO strings, timestamps normalize to aware UTC and Decimal values become exact strings. Naive times, floats/nonfinite decimals, secret keys, excessive nesting and oversized payloads are rejected. No whole ORM object or free-form child record is serialized.

Request context is captured automatically: server-derived canonical IP, keyed UA fingerprint, registered endpoint/method and a generated correlation ID. No raw token, password/hash, MFA secret/code, CSRF token, URL query, Authorization/Cookie header or arbitrary request body is recorded. SECRET_KEY rotation changes the UA fingerprint key and invalidates existing cookie/session bindings; this requires controlled reauthentication.

Standalone denial events use their own transaction and do not flush/commit the caller's pending changes. The PostgreSQL advisory lock and recent-event query cap persisted security events at **five per observed source IP per sliding minute across workers**. Further denials remain denied but their repeated events are suppressed. This bounds audit amplification; it is not login/TOTP throttling, which remains Stage 3B work. Production proxy configuration will affect the observed peer IP and must be reviewed before deployment. Session invalidation/challenge changes use the same limiter within their own atomic audit transaction. Operational last-seen touches produce no PII-bearing audit diffs.

Undeclared handlers fail closed before identity/database access; minimal health/static/404 behavior remains database-independent. Role/object/session denials on declared protected handlers use the security-event path. Required audit failures deny the sensitive operation; no test claims a failed event was durably recorded.

## Verification and review gate

Final execution on Python 3.12.12 / PostgreSQL 18.7 / macOS arm64:

| Check | Observed result |
|---|---|
| Full pytest suite with `SMS_TEST_PG_BIN` | **289 passed in 12.10s; zero skips** |
| Baseline before edits | 214 passed in 7.17s |
| Dependency consistency (`pip check`) | No broken requirements found |
| Python compilation | Exit 0 |
| Ruff `--select F` on changed security/model/audit/migration/test code | All checks passed |
| Ruff format check | 20 files already formatted |
| Local documentation links and traceability JSON | Links resolved; 42 requirement entries parsed |
| Revision 0001 and its SQL assets | Hash comparison confirms unchanged |

The increment adds 75 tests and changes 30 source/documentation paths (9 added, 21 modified), excluding OS metadata. No dependency pin changed. Evidence supports the scoped security portions of FR-02–06, FR-11, FR-18–19, FR-24, FR-32–33 and FR-42, and NFR-01–05 plus maintainability/testability. Traceability remains **in_progress**; full requirement acceptance and release gates are not marked complete.

 All DB tests run on the fixture-owned socket-only PostgreSQL 18.7 cluster, not SQLite or an external database. The prior 214-test baseline passed before editing. Tests add server-session expiry/revocation and concurrent invalidation; public/pending/full boundaries; CSRF; forged flags; MFA/password phase restrictions; role/object denials; action-bound step-up; safe redirect/no-replay behavior; atomic audit failures and shared denial-rate limits; stale-state/datetime/Decimal handling; scoped student queries and IDOR; populated upgrade/downgrade protections.

```bash
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q
.venv/bin/python -m pip check
.venv/bin/python -m compileall -q app migrations tests
```

No application forms or academic UI were added. Khmer profile fixtures still round-trip through PostgreSQL; this stage does not establish new mobile, Khmer shaping or PDF acceptance. No real child data, production credentials, commit or deployment was used. Database/code review and automated tests are evidence, not an independent security assessment or approval of full G1, the school policies or the next prompt.

Stage 3B still needs credential verification/throttling, secure token issuance/rotation, password/reset forms, encrypted MFA enrollment and replay prevention, step-up proof/confirmation UI, and real authenticated workflow acceptance. The Stage 2 constraint keeping MFA disabled remains intact; tests cannot create a working administrator full-MFA login by setting flags. Academic services, report authorization and release/UAT gates remain pending.

Technical references checked: [Flask security controls](https://flask.palletsprojects.com/en/stable/web-security/), [Flask-Login loading hooks](https://flask-login.readthedocs.io/en/latest/#custom-login-using-request-loader), and [SQLAlchemy transaction ownership](https://docs.sqlalchemy.org/en/21/orm/session_transaction.html). The installed Flask-Login 0.6.3 loader/remember-cookie source was also inspected and tested; invalid remember cookies cannot replace or block a valid server identity. Dependency pins are unchanged; references do not establish school policy.
