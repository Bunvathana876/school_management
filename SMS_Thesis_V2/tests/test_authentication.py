"""Stage 3B real PostgreSQL request flows and concurrent credential transitions."""

import json
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pyotp
import pytest
from cryptography.fernet import Fernet
from flask import render_template_string
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import create_app
from app.extensions import db
from app.models import AuditLog, AuthSession, AuthThrottle, User
from app.security import sessions, step_up
from app.security.decorators import object_required, role_required, step_up_required
from app.services import identity_service as service
from tests.conftest import make_synthetic_account as account

HTML = {"Accept": "text/html"}


@pytest.fixture
def auth_app(model_db, tmp_path, monkeypatch):
    _, original, _ = model_db
    key_file = tmp_path / "keys.json"
    key_file.write_text(
        json.dumps({"active": "v1", "keys": {"v1": Fernet.generate_key().decode()}})
    )
    key_file.chmod(0o600)
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": original.config["SQLALCHEMY_DATABASE_URI"],
            "MFA_KEY_FILE": str(key_file),
        }
    )
    now = [datetime.now(timezone.utc).replace(microsecond=0)]
    monkeypatch.setattr(sessions, "now_utc", lambda: now[0])
    # Import before patching sessions: lazy import would retain this test's clock
    # as the module's original function after monkeypatch teardown.
    monkeypatch.setattr(step_up, "now_utc", lambda: now[0])
    monkeypatch.setattr("app.blueprints.auth.now_utc", lambda: now[0])
    executed = []

    @app.get("/review/<int:item_id>")
    @role_required("teacher", "super_admin", "academic_admin")
    @object_required(lambda actor, item_id: item_id == 1)
    def review(item_id):
        return render_template_string(
            '<form method="post" action="/sensitive/1"><input name="csrf_token" value="{{ csrf_token() }}"></form>'
        )

    @app.route("/sensitive/<int:item_id>", methods=["GET", "POST"])
    @role_required("teacher", "super_admin", "academic_admin")
    @object_required(lambda actor, item_id: item_id == 1)
    @step_up_required(confirmation_endpoint="review")
    def sensitive(item_id):
        executed.append(item_id)
        return "executed"

    yield SimpleNamespace(
        app=app, now=now, key_file=key_file, executed=executed, model_db=model_db
    )
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def csrf(client, path="/login"):
    page = client.get(path, headers=HTML)
    assert page.status_code == 200
    return re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.text).group(1)


def post(client, path, data, form_path=None):
    return client.post(
        path, data={**data, "csrf_token": csrf(client, form_path or path)}, headers=HTML
    )


def sign_in(env, user, client=None, identifier=None):
    client = client or env.app.test_client()
    response = post(
        client,
        "/login",
        {"identifier": identifier or user.code, "password": user.password},
    )
    return client, response


def token(client):
    with client.session_transaction() as cookie:
        return cookie[sessions.TOKEN_KEY]


def record(env, client):
    with env.app.app_context(), Session(db.engine) as store:
        return store.scalar(
            select(AuthSession).where(
                AuthSession.token_digest == sessions.token_digest(token(client))
            )
        )


def enrolled(env, role="super_admin"):
    user = account(env, role)
    client, response = sign_in(env, user)
    assert response.location == "/mfa/setup"
    assert post(client, "/mfa/setup", {"intent": "begin"}).status_code == 200
    row = record(env, client)
    with env.app.app_context():
        secret = service._decrypt(
            row.pending_encrypted_secret,
            row.pending_key_version,
            f"pending:{user.id}:{row.id}",
        )
    response = post(client, "/mfa/setup", {"code": pyotp.TOTP(secret).at(env.now[0])})
    assert response.status_code == 303 and response.location == "/dashboard"
    return user, client, secret


@pytest.mark.parametrize(
    "role,path",
    [
        ("teacher", "/teacher/dashboard"),
        ("student", "/student/dashboard"),
        ("parent", "/parent/dashboard"),
    ],
)
def test_login_role_router_and_no_cross_role_access(auth_app, role, path):
    env = auth_app
    user = account(env, role)
    client, response = sign_in(env, user)
    assert response.status_code == 303 and response.location == "/dashboard"
    assert client.get("/dashboard").location == path
    assert client.get(path).status_code == 200
    assert client.get("/admin/super/dashboard").status_code == 403
    row = record(env, client)
    assert row.phase == "full" and row.token_digest != token(client)
    assert row.absolute_expires_at - row.password_verified_at == timedelta(hours=8)
    with client.session_transaction() as cookie:
        assert not set(cookie) & {"_user_id", "mfa_verified", "bound_ua", "last_seen"}


def test_account_email_and_code_alias_normalization(auth_app):
    user = account(auth_app, email="Teacher.Login@Example.Invalid")
    for identifier in ("  teacher.login@EXAMPLE.INVALID  ", user.code.lower()):
        client, response = sign_in(auth_app, user, identifier=identifier)
        assert response.status_code == 303
    client = auth_app.app.test_client()
    response = post(
        client,
        "/login",
        {"identifier": "profile-only@example.invalid", "password": user.password},
    )
    assert response.status_code == 401


def test_login_namespace_conflicts_rejected_in_database(auth_app):
    user = account(auth_app)
    with auth_app.app.app_context(), Session(db.engine) as store:
        store.add(
            User(
                user_code="OTHER-TEST",
                login_normalized=user.code.lower(),
                role="student",
                password_hash="unusable",
            )
        )
        with pytest.raises(Exception, match="unambiguous"):
            store.commit()


def test_lockout_fifth_attempt_exact_expiry_and_generic_response(auth_app):
    env, client = auth_app, auth_app.app.test_client()
    user = account(env)
    bad = {"identifier": user.code, "password": "wrong"}
    for _ in range(5):
        assert post(client, "/login", bad).status_code == 401
    with env.app.app_context(), Session(db.engine) as store:
        locked = store.get(User, user.id)
        assert locked.failed_login_attempts == 5
        assert locked.locked_until == env.now[0] + timedelta(minutes=15)
    assert sign_in(env, user, client)[1].status_code == 401
    env.now[0] += timedelta(minutes=15) - timedelta(microseconds=1)
    assert sign_in(env, user, client)[1].status_code == 401
    env.now[0] += timedelta(microseconds=1)
    assert sign_in(env, user, client)[1].status_code == 303
    with env.app.app_context(), Session(db.engine) as store:
        assert store.get(User, user.id).failed_login_attempts == 0


def test_unknown_inactive_and_bad_password_share_error(auth_app):
    user = account(auth_app)
    client = auth_app.app.test_client()
    for identifier in (user.code, "NOT-AN-ACCOUNT"):
        response = post(
            client, "/login", {"identifier": identifier, "password": "wrong"}
        )
        assert response.status_code == 401 and service.GENERIC_FAILURE in response.text
    with auth_app.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(User, user.id).is_active = False
    assert sign_in(auth_app, user, client)[1].status_code == 401


def test_concurrent_login_failures_cannot_lose_lockout(auth_app):
    user = account(auth_app)
    clients = [auth_app.app.test_client() for _ in range(7)]
    tokens = [csrf(c) for c in clients]

    def attempt(i):
        return (
            clients[i]
            .post(
                "/login",
                data={
                    "csrf_token": tokens[i],
                    "identifier": user.code,
                    "password": "wrong",
                },
            )
            .status_code
        )

    with ThreadPoolExecutor(max_workers=7) as pool:
        assert list(pool.map(attempt, range(7))) == [401] * 7
    with auth_app.app.app_context(), Session(db.engine) as store:
        user = store.get(User, user.id)
        assert user.failed_login_attempts == 5 and user.locked_until is not None


def test_shared_source_limit_across_accounts_and_spoofed_forwarded_header(auth_app):
    client = auth_app.app.test_client()
    for i in range(33):
        response = client.post(
            "/login",
            data={
                "csrf_token": csrf(client),
                "identifier": f"UNKNOWN-{i}",
                "password": "wrong",
            },
            headers={"X-Forwarded-For": f"192.0.2.{i}"},
        )
        assert response.status_code == 401
    with auth_app.app.app_context(), Session(db.engine) as store:
        assert (
            len(
                store.scalars(
                    select(AuditLog).where(AuditLog.action == "LOGIN_FAILED")
                ).all()
            )
            == 30
        )
        assert store.scalar(select(AuthThrottle.attempts)) == 30


def test_forced_change_rotation_revocation_and_password_policy(auth_app):
    env, user = auth_app, account(auth_app, must_change=True)
    client, response = sign_in(env, user)
    old = record(env, client)
    other, _ = sign_in(env, user)
    assert response.location == "/change-password"
    assert client.get("/teacher/dashboard", headers=HTML).location == "/change-password"
    new = secrets.token_urlsafe(24) + "Aa1"
    for password in ("Short1a", "a" * 16, "Password12345678", user.password):
        assert (
            post(
                client,
                "/change-password",
                {
                    "current_password": user.password,
                    "new_password": password,
                    "confirm_password": password,
                },
            ).status_code
            == 422
        )
    response = post(
        client,
        "/change-password",
        {
            "current_password": user.password,
            "new_password": new,
            "confirm_password": new,
        },
    )
    assert response.status_code == 303 and response.location == "/dashboard"
    current = record(env, client)
    assert current.id != old.id and current.auth_version > old.auth_version
    assert current.absolute_expires_at == old.absolute_expires_at
    assert other.get("/teacher/dashboard", headers=HTML).location == "/login"
    assert client.get("/change-password").status_code == 200
    assert sign_in(env, user)[1].status_code == 401


@pytest.mark.parametrize(
    "role,path",
    [
        ("super_admin", "/admin/super/dashboard"),
        ("academic_admin", "/admin/academic/dashboard"),
    ],
)
def test_admin_first_login_password_then_mfa_and_router(auth_app, role, path):
    env = auth_app
    user = account(env, role, must_change=True)
    client, response = sign_in(env, user)
    assert response.location == "/change-password"
    new = secrets.token_urlsafe(24) + "Aa1"
    response = post(
        client,
        "/change-password",
        {
            "current_password": user.password,
            "new_password": new,
            "confirm_password": new,
        },
    )
    assert response.location == "/mfa/setup"
    assert client.get(path, headers=HTML).location == "/mfa/setup"
    assert post(client, "/mfa/setup", {"intent": "begin"}).status_code == 200
    row = record(env, client)
    with env.app.app_context():
        secret = service._decrypt(
            row.pending_encrypted_secret,
            row.pending_key_version,
            f"pending:{user.id}:{row.id}",
        )
    assert (
        post(client, "/mfa/setup", {"code": pyotp.TOTP(secret).at(env.now[0])}).location
        == "/dashboard"
    )
    assert client.get("/dashboard").location == path
    assert client.get(path).status_code == 200
    if role == "super_admin":
        assert client.get("/admin/academic/dashboard").status_code == 403


def test_setup_requires_post_is_encrypted_and_expires(auth_app):
    env, user = auth_app, account(auth_app, "super_admin")
    client, _ = sign_in(env, user)
    page = client.get("/mfa/setup")
    assert "Start setup" in page.text and "base64," not in page.text
    assert record(env, client).pending_encrypted_secret is None
    assert client.post("/mfa/setup", data={"intent": "begin"}).status_code == 400
    page = post(client, "/mfa/setup", {"intent": "begin"})
    assert "data:image/png;base64," in page.text
    assert "data:" in page.headers["Content-Security-Policy"]
    row = record(env, client)
    with env.app.app_context():
        secret = service._decrypt(
            row.pending_encrypted_secret,
            row.pending_key_version,
            f"pending:{user.id}:{row.id}",
        )
    assert secret.encode() not in row.pending_encrypted_secret
    assert secret not in page.text
    env.now[0] += timedelta(minutes=10)
    assert (
        post(
            client, "/mfa/setup", {"code": pyotp.TOTP(secret).at(env.now[0])}
        ).status_code
        == 422
    )
    with env.app.app_context(), Session(db.engine) as store:
        assert not store.get(User, user.id).mfa_enabled


def test_mfa_replay_drift_and_code_is_not_echoed_or_audited(auth_app):
    env = auth_app
    user, client, secret = enrolled(env)
    old = record(env, client)
    second, response = sign_in(env, user)
    assert response.location == "/mfa/verify"
    code = pyotp.TOTP(secret).at(env.now[0])
    response = post(second, "/mfa/verify", {"code": code})
    assert response.status_code == 422 and f'value="{code}"' not in response.text
    env.now[0] += timedelta(seconds=60)
    assert (
        post(
            second,
            "/mfa/verify",
            {"code": pyotp.TOTP(secret).at(env.now[0] + timedelta(seconds=60))},
        ).status_code
        == 422
    )
    assert (
        post(
            second,
            "/mfa/verify",
            {"code": pyotp.TOTP(secret).at(env.now[0] - timedelta(seconds=30))},
        ).status_code
        == 303
    )
    with env.app.app_context(), Session(db.engine) as store:
        encoded = repr(
            [
                (x.before_data, x.after_data, x.source_context)
                for x in store.scalars(select(AuditLog))
            ]
        )
        assert (
            secret not in encoded
            and user.password not in encoded
            and token(client) not in encoded
        )
        assert store.get(User, user.id).mfa_enabled
    assert old.mfa_verified_at is not None


def test_concurrent_totp_accepts_exactly_once(auth_app):
    env = auth_app
    user, _, secret = enrolled(env)
    clients = [sign_in(env, user)[0] for _ in range(2)]
    tokens = [csrf(c, "/mfa/verify") for c in clients]
    env.now[0] += timedelta(seconds=30)
    code = pyotp.TOTP(secret).at(env.now[0])

    def attempt(i):
        return (
            clients[i]
            .post("/mfa/verify", data={"csrf_token": tokens[i], "code": code})
            .status_code
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, range(2))) == [303, 422]


def test_totp_rate_limit_shared_across_sessions(auth_app):
    env = auth_app
    user, _, secret = enrolled(env)
    client, _ = sign_in(env, user)
    env.now[0] += timedelta(seconds=30)
    valid = pyotp.TOTP(secret).at(env.now[0])
    wrong = str((int(valid) + 123) % 1000000).zfill(6)
    for _ in range(4):
        assert post(client, "/mfa/verify", {"code": wrong}).status_code == 422
    assert post(client, "/mfa/verify", {"code": valid}).status_code == 422
    env.now[0] += timedelta(minutes=15)
    assert (
        post(
            client, "/mfa/verify", {"code": pyotp.TOTP(secret).at(env.now[0])}
        ).status_code
        == 303
    )


def test_mfa_key_unavailable_and_ciphertext_context_fail_closed(auth_app):
    env, user = auth_app, account(auth_app, "super_admin")
    client, _ = sign_in(env, user)
    env.app.extensions["sms_mfa_keys"] = None
    assert post(client, "/mfa/setup", {"intent": "begin"}).status_code == 503
    with env.app.app_context(), Session(db.engine) as store:
        assert not store.get(User, user.id).mfa_enabled


def test_step_up_password_binding_rotation_safe_destination_no_post_replay(auth_app):
    env, user = auth_app, account(auth_app)
    client, _ = sign_in(env, user)
    old = record(env, client)
    assert (
        client.get("/sensitive/1?next=https://evil.invalid", headers=HTML).location
        == "/step-up"
    )
    with client.session_transaction() as cookie:
        cookie["step_up_next"] = "https://evil.invalid"
    assert post(client, "/step-up", {"password": "wrong"}).status_code == 422
    response = post(client, "/step-up", {"password": user.password})
    assert response.status_code == 303 and response.location == "/review/1"
    current = record(env, client)
    assert (
        current.id != old.id and current.absolute_expires_at == old.absolute_expires_at
    )
    assert env.executed == []
    assert client.get("/sensitive/1").status_code == 200
    assert (
        client.post(
            "/sensitive/1", data={"csrf_token": csrf(client, "/review/1")}
        ).status_code
        == 403
    )
    assert env.executed == [1]
    response = post(client, "/step-up", {"password": user.password})
    assert response.location == "/review/1"
    assert env.executed == [1]
    assert (
        client.post(
            "/sensitive/1", data={"csrf_token": csrf(client, "/review/1")}
        ).status_code
        == 200
    )
    assert env.executed == [1, 1]


def test_step_up_admin_requires_new_totp_and_exact_expiry(auth_app):
    env = auth_app
    user, client, secret = enrolled(env)
    assert client.get("/sensitive/1", headers=HTML).location == "/step-up"
    assert post(client, "/step-up", {"password": user.password}).status_code == 422
    env.now[0] += timedelta(seconds=30)
    assert (
        post(
            client,
            "/step-up",
            {"password": user.password, "code": pyotp.TOTP(secret).at(env.now[0])},
        ).status_code
        == 303
    )
    row = record(env, client)
    assert row.step_up_verified_at == row.mfa_verified_at
    env.now[0] += timedelta(seconds=300)
    assert client.get("/sensitive/1", headers=HTML).location == "/step-up"
    env.now[0] += timedelta(seconds=300)
    assert client.get("/step-up").status_code == 409


def test_logout_post_csrf_revokes_token_and_clears_cookie(auth_app):
    env, user = auth_app, account(auth_app)
    client, _ = sign_in(env, user)
    stolen = token(client)
    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 400
    response = post(client, "/logout", {}, form_path="/teacher/dashboard")
    assert response.location == "/login"
    with client.session_transaction() as cookie:
        assert sessions.TOKEN_KEY not in cookie
        cookie[sessions.TOKEN_KEY] = stolen
    assert client.get("/dashboard", headers=HTML).location == "/login"


@pytest.mark.parametrize(
    "operation",
    ["login", "failure", "password", "logout", "begin", "enroll", "verify", "step_up"],
)
def test_audit_failure_rolls_back_auth_transition(auth_app, operation):
    env = auth_app
    secret = None
    if operation == "verify":
        user, _, secret = enrolled(env)
        client, _ = sign_in(env, user)
        env.now[0] += timedelta(seconds=30)
    else:
        user = account(
            env, "super_admin" if operation in {"begin", "enroll"} else "teacher"
        )
        client, _ = sign_in(env, user)
    if operation == "enroll":
        post(client, "/mfa/setup", {"intent": "begin"})
        row = record(env, client)
        with env.app.app_context():
            secret = service._decrypt(
                row.pending_encrypted_secret,
                row.pending_key_version,
                f"pending:{user.id}:{row.id}",
            )
    if operation == "step_up":
        client.get("/sensitive/1", headers=HTML)
    path, data, form_path = {
        "login": (
            "/login",
            {"identifier": user.code, "password": user.password},
            "/login",
        ),
        "failure": ("/login", {"identifier": user.code, "password": "wrong"}, "/login"),
        "password": (
            "/change-password",
            {
                "current_password": user.password,
                "new_password": "Synthetic new phrase 42",
                "confirm_password": "Synthetic new phrase 42",
            },
            "/change-password",
        ),
        "logout": ("/logout", {}, "/teacher/dashboard"),
        "begin": ("/mfa/setup", {"intent": "begin"}, "/mfa/setup"),
        "enroll": (
            "/mfa/setup",
            {"code": pyotp.TOTP(secret).at(env.now[0]) if secret else "000000"},
            "/mfa/setup",
        ),
        "verify": (
            "/mfa/verify",
            {"code": pyotp.TOTP(secret).at(env.now[0]) if secret else "000000"},
            "/mfa/verify",
        ),
        "step_up": ("/step-up", {"password": user.password}, "/step-up"),
    }[operation]
    csrf_value = csrf(client, form_path)
    before = record(env, client)
    with env.app.app_context(), Session(db.engine) as store:
        initial = store.get(User, user.id)
        state = (
            initial.auth_version,
            initial.password_hash,
            initial.mfa_enabled,
            initial.mfa_last_accepted_step,
            initial.failed_login_attempts,
        )
        count = store.query(AuthSession).count()
    cluster = env.model_db[0]
    with cluster.connect() as conn, conn.cursor() as cur:
        cur.execute("REVOKE INSERT ON audit_logs FROM sms_app_user")
    try:
        response = client.post(path, data={**data, "csrf_token": csrf_value})
        assert response.status_code == 503
    finally:
        with cluster.connect() as conn, conn.cursor() as cur:
            cur.execute("GRANT INSERT ON audit_logs TO sms_app_user")
    assert record(env, client).id == before.id
    assert (
        record(env, client).pending_encrypted_secret == before.pending_encrypted_secret
    )
    with env.app.app_context(), Session(db.engine) as store:
        initial = store.get(User, user.id)
        assert state == (
            initial.auth_version,
            initial.password_hash,
            initial.mfa_enabled,
            initial.mfa_last_accepted_step,
            initial.failed_login_attempts,
        )
        assert store.query(AuthSession).count() == count
        assert store.get(AuthSession, before.id).revoked_at is None


@pytest.mark.parametrize(
    "path",
    ["/login", "/change-password", "/mfa/setup", "/mfa/verify", "/step-up", "/logout"],
)
def test_all_auth_mutations_require_csrf(auth_app, path):
    assert auth_app.app.test_client().post(path).status_code == 400


def test_mfa_is_never_anonymous_or_cookie_authorized(auth_app):
    client = auth_app.app.test_client()
    with client.session_transaction() as cookie:
        cookie.update(_user_id="1", mfa_verified=True, phase="full")
    assert client.get("/mfa/verify", headers=HTML).location == "/login"
    assert client.get("/mfa/setup", headers=HTML).location == "/login"


def test_private_key_file_permissions_and_invalid_keys(auth_app):
    env = auth_app
    env.key_file.chmod(0o644)
    with pytest.raises(ValueError, match="private, valid"):
        create_app({"TESTING": True, "MFA_KEY_FILE": str(env.key_file)})

    env.key_file.chmod(0o600)
    env.key_file.write_text('{"active":"v1","keys":{"v1":"invalid"}}')
    with pytest.raises(ValueError, match="private, valid"):
        create_app({"TESTING": True, "MFA_KEY_FILE": str(env.key_file)})


def test_production_requires_external_mfa_key():
    from tests.test_foundation import configured

    with pytest.raises(ValueError, match="MFA_KEY_FILE"):
        create_app(configured("production"))


@pytest.mark.parametrize(
    "length,allowed", [(14, False), (15, True), (64, True), (256, True), (257, False)]
)
def test_password_length_boundaries(length, allowed):
    assert (service.password_error("Aa1" + "z" * (length - 3)) is None) is allowed


def test_ciphertext_is_bound_to_user_and_rotated_key_versions(auth_app):
    env = auth_app
    user, _, secret = enrolled(env)
    with env.app.app_context(), Session(db.engine) as store:
        row = store.get(User, user.id)
        cipher, version = row.encrypted_mfa_secret, row.mfa_key_version
        from werkzeug.exceptions import ServiceUnavailable

        with pytest.raises(ServiceUnavailable):
            service._decrypt(cipher, version, f"user:{user.id + 1}")
        with pytest.raises(ServiceUnavailable):
            service._decrypt(cipher[:-1] + b"!", version, f"user:{user.id}")
        old_keys = env.app.extensions["sms_mfa_keys"][1]
        env.app.extensions["sms_mfa_keys"] = (
            "v2",
            {**old_keys, "v2": Fernet(Fernet.generate_key())},
        )
        assert service._decrypt(cipher, version, f"user:{user.id}") == secret
        new_cipher, new_version = service._encrypt(secret, f"user:{user.id}")
        assert new_version == "v2" and new_cipher != cipher
        assert service._decrypt(new_cipher, new_version, f"user:{user.id}") == secret


@pytest.mark.parametrize("elapsed", [timedelta(minutes=20), timedelta(hours=8)])
def test_real_issued_session_does_not_survive_expiry(auth_app, elapsed):
    env, user = auth_app, account(auth_app)
    client, _ = sign_in(env, user)
    env.now[0] += elapsed
    assert client.get("/dashboard", headers=HTML).location == "/login"


def test_ua_change_revokes_real_session_and_login_escapes_identifier(auth_app):
    env, user = auth_app, account(auth_app)
    client, _ = sign_in(env, user)
    assert (
        client.get(
            "/dashboard", headers={**HTML, "User-Agent": "different-browser"}
        ).location
        == "/login"
    )
    response = post(
        client,
        "/login",
        {"identifier": '<script>alert("x")</script>', "password": "wrong"},
    )
    assert "<script>" not in response.text and "&lt;script&gt;" in response.text


def test_concurrent_logout_cannot_be_reversed_by_mfa(auth_app):
    env = auth_app
    user, _, secret = enrolled(env)
    client, _ = sign_in(env, user)
    old_token = token(client)
    other = env.app.test_client()
    with other.session_transaction() as cookie:
        cookie[sessions.TOKEN_KEY] = old_token
    mfa_csrf, logout_csrf = csrf(client, "/mfa/verify"), csrf(other, "/mfa/verify")
    env.now[0] += timedelta(seconds=30)
    # If MFA rotates first, logout against the old token fails; if logout wins,
    # MFA fails. No transaction can revive the old session.
    with ThreadPoolExecutor(max_workers=2) as pool:
        verify = pool.submit(
            client.post,
            "/mfa/verify",
            data={"csrf_token": mfa_csrf, "code": pyotp.TOTP(secret).at(env.now[0])},
        )
        signout = pool.submit(other.post, "/logout", data={"csrf_token": logout_csrf})
        statuses = [verify.result().status_code, signout.result().status_code]
    assert sorted(statuses) == [303, 403]
    with env.app.app_context(), Session(db.engine) as store:
        row = store.scalar(
            select(AuthSession).where(
                AuthSession.token_digest == sessions.token_digest(old_token)
            )
        )
        assert row.revoked_at is not None
