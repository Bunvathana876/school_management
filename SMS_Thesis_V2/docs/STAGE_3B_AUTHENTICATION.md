# Stage 3B — Authentication and MFA

Implemented and locally verified on **03 December 2026**. This is the requested authentication increment, not approval of the complete G1 gate or a production deployment. The user's earlier architecture/schema and super-admin separation decisions remain in effect.

**Later increment:** [Stage 4](STAGE_4_SUPER_ADMIN.md) adds account/reset/audit administration and moves the super-admin home to `/admin/super/dashboard`. [Stage 5A](STAGE_5A_ACADEMIC_SETUP.md) adds academic setup and moves the academic home to `/admin/academic/dashboard`. The route table and deferred-scope notes below preserve the Stage 3B checkpoint.

## Decisions and scope

The user approved **“Approve cryptography with external key file”** and **“Use existing account login identifier”**. The latter question explicitly retained the architecture's 15–256-character password length and server-side phases. This stage adds `cryptography==51.0.0`, tested with the existing pinned CFFI/Python environment. The implementation uses the library's [Fernet authenticated encryption](https://cryptography.io/en/stable/fernet/); no custom cipher is implemented. Bootstrap 5.3.8 CSS is vendored locally with its MIT license; no CDN or JavaScript is needed.

The requested historical cookie flags are **not proof**. The browser carries `sms_session_token` and CSRF state; authoritative UA binding, last activity, phase, MFA and step-up times remain in `auth_sessions`. MFA routes retain `@auth_phase_required`, not `@public`. Existing `@public` login metadata and all five gates remain intact. Super admin has identity/security access only.

No new account email column is introduced. Login matches the normalized account identifier or `user_code`. An email works only when already provisioned as the account's unique `login_normalized`; teacher/guardian contact emails are never used as credentials. Account provisioning/email verification remains outside this stage. Revision 0003 rejects cross-account collisions between login identifiers and user codes; it refuses an upgrade with an existing ambiguous namespace instead of choosing an account silently.

## Route and service contracts

| Route | Access and behavior |
|---|---|
| GET/POST `/login` | Public form, CSRF on POST; generic failure; code/account login; successful password verification issues a rotated pending-password, pending-MFA or full token; logs `LOGIN_SUCCESS`/`LOGIN_FAILED` |
| GET/POST `/change-password` | Pending password or full own account; requires current password, 15–256 characters, upper/lower/digit, confirmation, a small common-password denylist, and a different password; auth-version increment invalidates earlier sessions |
| GET/POST `/mfa/setup` | Pending MFA, unenrolled account; CSRF-protected **Start setup** POST creates an encrypted pending secret; GET only displays existing setup; QR stays inline/private; setup expires at 10 minutes or session expiry; first valid code enables MFA |
| GET/POST `/mfa/verify` | Pending MFA only; six ASCII digits, 30-second TOTP, ±1 step drift, atomically accepts only a step greater than the last accepted step |
| GET/POST `/step-up` | Full own account with an unexpired server challenge; password plus a new TOTP if enrolled; rotates token, stores action-bound server proof, returns 303 to the server-validated GET confirmation; absent/expired challenge returns 409 |
| POST `/logout` | All authenticated phases; CSRF, atomic server revocation and `LOGOUT`, browser state cleared, 303 to login; GET is 405 |
| GET `/dashboard` | Full authentication; redirects to the role destination below |

| Role | Home |
|---|---|
| `super_admin` | `/super-admin/dashboard` |
| `academic_admin` | `/academic/dashboard` |
| `teacher` | `/teacher/dashboard` |
| `student` | `/student/dashboard` |
| `parent` | `/parent/dashboard` |

Homes are honest account landing pages with password-change/sign-out controls. They expose no student records, counts, guardian links or academic workflows. This does not complete FR-30–34. Account/password-reset/recovery administration is not shipped by this request; there is no bypass, public recovery endpoint or generated recovery-code export.

`identity_service` revalidates the live session/account under the existing PostgreSQL `sms:domain-write` transaction lock before each mutation. Domain/auth state and allowlisted audit commit together. The response adopts a new token **after** commit. The original eight-hour deadline survives password/MFA/step-up rotations; login with freshly verified credentials begins a new deadline. Inactivity expires at 20 minutes; step-up and challenges expire at 300 seconds. Already enrolled MFA is enforced on any role, while enrollment is currently required for the two administrator roles.

Step-up uses the existing action/endpoint/method/route-argument digest. Cookie `step_up_next` and posted `next` are ignored. Proof never automatically replays a mutation. The destination must independently reauthorize and show an explicit confirmation; the final mutation must use `authorized_transaction` with its object check and step-up action. No sensitive business mutation is added here. A challenged unsafe request stays denied; the future action UI must offer the step-up flow and a fresh submit.

## Attempt limits and audit

Account login: five failed password attempts lock for 15 minutes. Attempts while locked do not extend the deadline; at expiry the failure streak resets. Successful login clears the streak. Unknown, inactive, wrong-password and locked accounts use the same response message/status; unknown accounts still execute a password-hash comparison.

All credential operations share a database source bucket: at most **30 attempts per 15-minute fixed window** per server-observed remote address. MFA verification has a **five-attempt/account/window** bucket shared across sessions and step-up. Password reauthentication/change has a separate five-attempt/account/window bucket; starting enrollment also has a five-attempt bucket. Successful attempts count toward these safety limits. Limits do not use process-local counters and blocked traffic does not extend a window. HMAC bucket keys contain no raw login or IP. The source limiter ignores untrusted forwarding headers.

These are conservative demonstration limits under unresolved D-12. Before deployment, review shared school NAT addresses and the trusted proxy topology; without that review many legitimate users can share one bucket. The existing global write lock serializes credential hashing with other writes; load targets are not claimed. Throttle rows are reused, never runtime-deleted; retention and operator maintenance require later review.

Failed attempts within the source budget are audited. Requests beyond a bucket budget remain denied without appending unbounded duplicate events. Successful transitions, setup start, password change, MFA and step-up have explicit audit actions. Payloads contain only session phase; request metadata uses the existing minimized source context. No identifier supplied by an unknown user, password, code, QR, secret, ciphertext or raw session token enters an audit payload. Audit failure returns generic 503 and rolls back the authentication mutation, counters and proof together.

## Migration and key setup

Revision **0003** follows 0002 and leaves both earlier migrations unchanged. It replaces the disabled-MFA placeholder constraint with complete encrypted-state checks; adds encrypted pending enrollment, key version and expiry to `auth_sessions`; adds `auth_throttles`; guards the login namespace and monotonically accepted MFA step. Database checks validate structural consistency; actual ciphertext authenticity/context is verified by Fernet in the service. The runtime role gets SELECT/INSERT/UPDATE on the new throttle table, no DELETE/TRUNCATE or function execution. Audit privileges remain append-only.

Use the existing owner-only migration process in [Stage 2](STAGE_2_MODELS.md), then reapply `scripts/apply_runtime_grants.sql` before runtime traffic. Never set an owner URL in the runtime app. Empty upgrade/downgrade and populated 0001/0002 upgrades are tested. Downgrade refuses populated MFA/pending-enrollment/throttle state; use reviewed forward repair for a working installation. It never silently discards credentials or history.

Create the key ring **outside the repository**, with access limited to the application OS user. The following creates a new file exclusively and never prints a key:

```bash
.venv/bin/python - <<'PY'
import json, os
from pathlib import Path
from cryptography.fernet import Fernet

directory = Path.home() / '.config' / 'sms'
directory.mkdir(parents=True, mode=0o700, exist_ok=True)
path = directory / 'mfa-keys.json'
descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(descriptor, 'w') as handle:
    json.dump({'active': 'v1', 'keys': {'v1': Fernet.generate_key().decode()}}, handle)
print('Created a private MFA key ring; retain a protected backup separately from the database.')
PY
```

Set `SMS_MFA_KEY_FILE` to that absolute path in protected runtime configuration; `.env.example` contains only the variable name. The app loads an owner-only regular file, rejects symlinks/insecure permissions/invalid keys, and stores parsed key objects in its extension state. It accepts at most five named versions. In development/testing, a missing path allows health/migrations to start but **MFA operations return 503**, so administrators cannot reach their workspace. Production requires the external key-file path at startup; invalid files fail startup in every environment. Configure and validate it before demonstrating admin login. All workers need the same session secret and key ring. Never substitute an ephemeral key in production.

Each ciphertext includes its expected purpose and user ID; pending enrollment additionally binds the session ID. Moving ciphertext between users/sessions fails closed. The active version encrypts new secrets; old versions remain readable while present. Tests verify old/new key compatibility and tampered/context-mismatched ciphertext rejection. Keep old keys until a separately reviewed, audited re-encryption/backup procedure has completed. This stage does not implement a bulk rotation CLI or a restore drill. Losing a key cannot be repaired by bypassing MFA.

After migration and key configuration, use the existing hidden-prompt `flask seed-initial` for a local synthetic administrator, then visit `/login`, change the initial password and enroll an authenticator. No default password or real school data is supplied.

## Verification and traceability

Environment: Python 3.12.12, PostgreSQL 18.7, macOS arm64, existing exact dependency pins plus cryptography 51.0.0. Tests create their own socket-only disposable PostgreSQL cluster; no external or production database is used.

```bash
SMS_TEST_PG_BIN=/absolute/path/to/postgresql18/bin .venv/bin/python -m pytest -q --tb=short
.venv/bin/python -m pip check
.venv/bin/python -m compileall -q app migrations tests
```

Observed result: **338 passed, zero skipped, 23.16 seconds** (baseline 289; 49 additional cases). `pip check`, compilation and Ruff on the auth blueprints/forms/service, factory/config/models, migration 0003 and authentication/foundation/migration test files passed. Public-page smoke tests explicitly forbid database connections; protected-route tests use the private PostgreSQL fixture. The first migration attempt exposed Alembic double-prefixing a constraint name; it was corrected with `op.f`, then lifecycle/schema parity tests passed. No unsuccessful run is counted as acceptance.

| Requirement / evidence | Verified behavior |
|---|---|
| FR-02 / AT-02; NFR-01,03,12 | Five-role routing; account email/code aliases; generic failures; lockout exact expiry; seven concurrent failures; shared source throttle; forced/voluntary password changes; session rotation, original deadline, expiry, UA revocation; POST logout and token replay denial |
| FR-03 / AT-03; NFR-01,06 | Admin enrollment before access; encrypted pending secret; setup expiry; code drift/replay; two concurrent verifications accept once; logout/verification race; per-account throttles; step-up password + fresh MFA, expiry, safe destination and no automatic POST replay |
| FR-04 / AT-04; NFR-02–04 | Existing five-gate/ABAC negative tests retained; pending MFA never public; forged cookie flags denied; super admin cannot enter academic home; no academic data enabled |
| FR-05 partial / AT-05; NFR-05,12 | Audit redaction; injected audit INSERT failure rolls back login success/failure, password change, setup start, enrollment, verification, step-up and logout; actual PostgreSQL grants remain restricted |
| NFR-06,11,14 | Migration metadata parity, empty round trip, preserved populated earlier revisions, downgrade refusal, shared-counter/TOTP races, key-file validation and key-version compatibility |
| NFR-08 partial | Browser sign-in → forced change → teacher home → voluntary password page → POST sign-out; 360px and 1280px layouts, 640px reflow, identifier-to-password keyboard focus; zero external resource requests |

Browser inspection used a separate disposable PostgreSQL instance and random synthetic credentials. Mobile login and desktop home screenshots were visually reviewed; no horizontal overflow was observed. The only browser console issue was the unimplemented `/favicon.ico` request returning 404. CSS is local; QR image `data:` permission is restricted to the setup response and all responses are `no-store`. New labels are English; native-reader Khmer translation/font shaping, assistive-technology audit, actual 200% browser zoom, physical authenticator scanning and production HTTPS/proxy/Linux checks remain manual verification. No full accessibility or localization certification is claimed.

Files: auth/role blueprints, `forms/auth.py`, `services/identity_service.py`, auth templates/local CSS and Bootstrap license; changes to factory/config/models/audit actions/session phases; migration 0003, runtime grants, environment example; authentication/migration tests and the earlier probe fixtures adapted to registered auth endpoints. `ARCHITECTURE.md`, README and planning/traceability checkpoints are updated. No commit or deployment was made. The package has no Git repository initialized.

Remaining review gate: recovery/reset and identity verification policy, account/audit administration, production key custody/backup/rotation/restore, proxy/rate-limit tuning, larger common-password/breached-password coverage, load testing and localized UX. D-08/D-12 and complete G1 acceptance remain open; these are not implemented by silently expanding Stage 3B.
