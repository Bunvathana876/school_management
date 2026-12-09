"""Stage 3A real PostgreSQL gate tests; probe routes are test-only, not login UI."""

from datetime import datetime, timedelta, timezone
import secrets
from types import SimpleNamespace

import pytest
from flask import g
from flask_login import current_user
from flask_wtf.csrf import generate_csrf
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import create_app
from app.extensions import db
from app.models import User, AuthSession, AuditLog
from app.security.decorators import (
    public,
    role_required,
    auth_phase_required,
    step_up_required,
    object_required,
)
from app.security.sessions import TOKEN_KEY, token_digest
from app.services.audit_service import fingerprint


@pytest.fixture
def security_app(model_db):
    _, original, _ = model_db
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": original.config["SQLALCHEMY_DATABASE_URI"],
        }
    )
    calls = []
    for endpoint in list(app.view_functions):
        if endpoint.startswith("auth."):
            app.view_functions.pop(endpoint)

    @app.route("/login", methods=["GET", "POST"], endpoint="auth.login")
    @public
    def login():
        return {"csrf": generate_csrf(), "authenticated": current_user.is_authenticated}

    for endpoint, path, phases in (
        ("auth.change_password", "/change-password", ("pending_password",)),
        ("auth.mfa_setup", "/mfa/setup", ("pending_mfa",)),
        ("auth.mfa_verify", "/mfa/verify", ("pending_mfa",)),
        ("auth.logout", "/logout", ("pending_password", "pending_mfa", "full")),
        ("auth.step_up_verify", "/step-up", ("full",)),
    ):

        def phase_probe():
            return {
                "phase": g.sms_identity.phase,
                "authenticated": current_user.is_authenticated,
            }

        app.add_url_rule(
            path,
            endpoint,
            auth_phase_required(*phases)(phase_probe),
            methods=["GET", "POST"],
        )

    @app.route("/teacher", methods=["GET", "POST"])
    @role_required("teacher")
    def teacher():
        calls.append("teacher")
        return {"id": current_user.id, "role": current_user.role}

    @app.get("/student")
    @role_required("student")
    def student():
        return {"id": current_user.id, "role": current_user.role}

    @app.get("/admin")
    @role_required("academic_admin", "super_admin")
    def admin():
        return {"role": current_user.role}

    @app.get("/poll")
    @role_required("teacher", touch_activity=False)
    def poll():
        return "ok"

    @app.get("/confirm/<int:item_id>")
    @role_required("teacher")
    @object_required(lambda user, item_id: item_id == 1)
    def confirm(item_id):
        return {"confirm": item_id}

    @app.route("/sensitive/<int:item_id>", methods=["GET", "POST"])
    @role_required("teacher")
    @step_up_required(confirmation_endpoint="confirm")
    @object_required(lambda user, item_id: item_id == 1)
    def sensitive(item_id):
        calls.append("sensitive")
        return "sensitive executed"

    @app.get("/undeclared")
    def undeclared():
        pytest.fail("Undeclared view executed")

    @app.get("/false-public")
    @public
    def false_public():
        pytest.fail("Arbitrary public endpoint executed")

    yield app, calls
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def issue(
    app,
    *,
    role="teacher",
    phase="full",
    must_change=False,
    now=None,
    age=0,
    last_seen=None,
    revoked=False,
    auth_version=None,
    ua="Synthetic browser",
):
    # Synthetic setup directly creates a server record. No public issuance API.
    moment = now or datetime.now(timezone.utc)
    raw = secrets.token_urlsafe(32)
    with (
        app.app_context(),
        Session(db.engine, expire_on_commit=False) as store,
        store.begin(),
    ):
        code = "TEST-" + secrets.token_hex(4).upper()
        user = User(
            user_code=code,
            login_normalized=code,
            role=role,
            password_hash="unusable-test-hash",
            must_change_password=must_change,
        )
        store.add(user)
        store.flush()
        issued = moment - timedelta(seconds=age)
        record = AuthSession(
            user_id=user.id,
            token_digest=token_digest(raw),
            phase=phase,
            auth_version=auth_version or user.auth_version,
            issued_at=issued,
            password_verified_at=issued,
            last_seen_at=last_seen or issued,
            absolute_expires_at=issued + timedelta(hours=8),
            ua_fingerprint=fingerprint(ua, "ua"),
            revoked_at=moment if revoked else None,
        )
        store.add(record)
        store.flush()
        ids = (user.id, record.id)
    client = app.test_client()
    with client.session_transaction() as stored:
        stored[TOKEN_KEY] = raw
    return SimpleNamespace(
        client=client, user_id=ids[0], session_id=ids[1], raw=raw, ua=ua, now=moment
    )


def get(identity, path, **kwargs):
    return identity.client.get(
        path, headers={"User-Agent": identity.ua, "Accept": "text/html"}, **kwargs
    )


def test_cookie_claims_do_not_authenticate(security_app):
    app, calls = security_app
    client = app.test_client()
    with client.session_transaction() as stored:
        stored.update(
            _user_id="1",
            role="teacher",
            phase="full",
            mfa_verified=True,
            last_seen=10**12,
            step_up_verified_at=10**12,
        )
    response = client.get("/teacher", headers={"Accept": "text/html"})
    assert response.status_code == 302 and response.location == "/login"
    assert calls == []
    with client.session_transaction() as stored:
        assert not stored


def test_full_teacher_role_and_opaque_token(security_app):
    app, calls = security_app
    identity = issue(app)
    assert get(identity, "/teacher").json == {"id": identity.user_id, "role": "teacher"}
    assert get(identity, "/student").status_code == 403
    with app.app_context():
        row = db.session.get(AuthSession, identity.session_id)
        assert row.token_digest != identity.raw and len(row.token_digest) == 64
        events = db.session.scalars(select(AuditLog)).all()
        assert events[-1].action == "AUTHORIZATION_DENIED"
        assert identity.raw not in repr(events[-1].source_context)


@pytest.mark.parametrize("role", ["super_admin", "academic_admin"])
def test_admin_cookie_mfa_flags_do_not_bypass_server_mfa(security_app, role):
    app, _ = security_app
    identity = issue(app, role=role, phase="pending_mfa")
    with identity.client.session_transaction() as stored:
        stored["mfa_verified"] = True
        stored["phase"] = "full"
    assert get(identity, "/admin").location == "/mfa/setup"
    response = get(identity, "/mfa/setup")
    assert response.json == {"phase": "pending_mfa", "authenticated": False}
    assert get(identity, "/teacher").location == "/mfa/setup"


def test_password_phase_precedes_mfa_and_is_not_full_identity(security_app):
    app, _ = security_app
    identity = issue(
        app, role="academic_admin", phase="pending_password", must_change=True
    )
    assert get(identity, "/admin").location == "/change-password"
    assert get(identity, "/change-password").json == {
        "phase": "pending_password",
        "authenticated": False,
    }
    assert get(identity, "/mfa/setup").location == "/change-password"


@pytest.mark.parametrize("age,allowed", [(1199, True), (1200, False), (1201, False)])
def test_idle_boundary_server_time(security_app, monkeypatch, age, allowed):
    app, _ = security_app
    now = datetime.now(timezone.utc)
    monkeypatch.setattr("app.security.sessions.now_utc", lambda: now)
    identity = issue(app, now=now, age=age)
    response = get(identity, "/teacher")
    assert response.status_code == (200 if allowed else 302)
    with app.app_context():
        row = db.session.get(AuthSession, identity.session_id)
        assert (row.revoked_at is None) == allowed


@pytest.mark.parametrize("age,allowed", [(28799, True), (28800, False)])
def test_absolute_expiry_not_extended_by_activity(
    security_app, monkeypatch, age, allowed
):
    app, _ = security_app
    now = datetime.now(timezone.utc)
    monkeypatch.setattr("app.security.sessions.now_utc", lambda: now)
    identity = issue(app, now=now, age=age, last_seen=now - timedelta(seconds=10))
    assert get(identity, "/teacher").status_code == (200 if allowed else 302)


def test_background_poll_does_not_refresh_idle_clock(security_app, monkeypatch):
    app, _ = security_app
    now = datetime.now(timezone.utc)
    monkeypatch.setattr("app.security.sessions.now_utc", lambda: now)
    identity = issue(app, now=now, age=1199)
    assert get(identity, "/poll").status_code == 200
    monkeypatch.setattr(
        "app.security.sessions.now_utc", lambda: now + timedelta(seconds=1)
    )
    assert get(identity, "/poll").status_code == 302


@pytest.mark.parametrize(
    "change", ["disable", "role", "password", "must_change", "revoked"]
)
def test_database_changes_revoke_on_next_request(security_app, change):
    app, _ = security_app
    identity = issue(app)
    assert get(identity, "/teacher").status_code == 200
    with app.app_context(), Session(db.engine) as store, store.begin():
        user = store.get(User, identity.user_id)
        if change == "disable":
            user.is_active = False
        if change == "role":
            user.role = "student"
        if change == "password":
            user.set_password("Synthetic replacement passphrase")
        if change == "must_change":
            user.must_change_password = True
        if change == "revoked":
            store.get(AuthSession, identity.session_id).revoked_at = datetime.now(
                timezone.utc
            )
    assert get(identity, "/teacher").location == "/login"


def test_ua_change_revokes_and_records_minimized_metadata(security_app):
    app, _ = security_app
    identity = issue(app)
    response = identity.client.get(
        "/teacher",
        headers={
            "User-Agent": "Different synthetic browser",
            "Accept": "text/html",
            "X-Forwarded-For": "203.0.113.10",
        },
    )
    assert response.location == "/login"
    with app.app_context():
        event = db.session.scalar(
            select(AuditLog).where(AuditLog.action == "SESSION_HIJACK_DETECTED")
        )
        assert event.source_context["remote_addr"] == "127.0.0.1"
        assert "Different synthetic browser" not in repr(event.source_context)
        assert db.session.get(AuthSession, identity.session_id).revoked_at is not None


def test_public_and_pending_routes_cannot_be_forged(security_app):
    app, _ = security_app
    client = app.test_client()
    assert client.get("/false-public").status_code == 403
    assert client.get("/undeclared").status_code == 403
    assert client.get("/mfa/setup").status_code == 403
    assert (
        client.get("/teacher", headers={"Accept": "application/json"}).status_code
        == 403
    )


def test_csrf_precedes_identity_and_unsafe_requests_do_not_redirect(security_app):
    app, calls = security_app
    identity = issue(app)
    assert identity.client.post("/teacher").status_code == 400
    csrf = get(identity, "/login").json["csrf"]
    assert (
        identity.client.post(
            "/teacher", headers={"User-Agent": identity.ua, "X-CSRFToken": csrf}
        ).status_code
        == 200
    )
    identity.client.delete_cookie("session")
    csrf = identity.client.get("/login").json["csrf"]
    response = identity.client.post(
        "/teacher", headers={"X-CSRFToken": csrf, "Accept": "text/html"}
    )
    assert response.status_code == 403 and "Location" not in response.headers


def test_step_up_missing_proof_bound_challenge_no_query_or_replay(security_app):
    app, calls = security_app
    identity = issue(app)
    response = get(
        identity, "/sensitive/1?next=https://evil.invalid&password=synthetic"
    )
    assert response.location == "/step-up" and calls == []
    with app.app_context():
        row = db.session.get(AuthSession, identity.session_id)
        assert (
            row.confirmation_endpoint == "confirm"
            and row.confirmation_view_args == {"item_id": 1}
        )
        assert row.pending_action_digest and row.step_up_verified_at is None
    with identity.client.session_transaction() as stored:
        assert stored["step_up_next"] == "/confirm/1"


def test_object_and_role_denials_happen_before_step_up(security_app):
    app, _ = security_app
    identity = issue(app)
    assert get(identity, "/sensitive/2").status_code == 403
    with app.app_context():
        assert (
            db.session.get(AuthSession, identity.session_id).pending_action_digest
            is None
        )
    other = issue(app, role="student")
    assert get(other, "/sensitive/1").status_code == 403


@pytest.mark.parametrize("age,valid", [(299, True), (300, False), (-1, False)])
def test_step_up_freshness_server_record(security_app, monkeypatch, age, valid):
    from app.security.step_up import action_digest

    app, calls = security_app
    now = datetime.now(timezone.utc)
    monkeypatch.setattr("app.security.sessions.now_utc", lambda: now)
    monkeypatch.setattr("app.security.step_up.now_utc", lambda: now)
    identity = issue(app, now=now, age=600, last_seen=now - timedelta(seconds=10))
    with app.test_request_context("/sensitive/1"):
        digest = action_digest()
    with app.app_context(), Session(db.engine) as store, store.begin():
        row = store.get(AuthSession, identity.session_id)
        row.step_up_verified_at = now - timedelta(seconds=age)
        row.step_up_action_digest = digest
    assert get(identity, "/sensitive/1").status_code == (200 if valid else 302)
    assert calls == (["sensitive"] if valid else [])


def test_cookie_step_up_timestamp_cannot_grant_access(security_app):
    app, calls = security_app
    identity = issue(app)
    with identity.client.session_transaction() as stored:
        stored["step_up_verified_at"] = datetime.now(timezone.utc).timestamp()
    assert get(identity, "/sensitive/1").location == "/step-up"
    assert not calls


def test_required_audit_failure_denies_without_exposing_sql(security_app, model_db):
    app, calls = security_app
    identity = issue(app)
    cluster, _, _ = model_db
    with cluster.connect() as conn, conn.cursor() as cursor:
        cursor.execute("REVOKE INSERT ON audit_logs FROM sms_app_user")
    try:
        response = get(identity, "/student")
        assert response.status_code == 503 and calls == []
        assert (
            "permission denied" not in response.text and "SELECT" not in response.text
        )
    finally:
        cluster.run_script("apply_runtime_grants.sql")


def test_unsafe_step_up_never_replays_or_redirects(security_app):
    app, calls = security_app
    identity = issue(app)
    token = get(identity, "/login").json["csrf"]
    response = identity.client.post(
        "/sensitive/1",
        headers={
            "User-Agent": identity.ua,
            "X-CSRFToken": token,
            "Accept": "text/html",
        },
        data={"password": "synthetic", "value": "new"},
    )
    assert (
        response.status_code == 403
        and "Location" not in response.headers
        and calls == []
    )
    with app.app_context():
        record = db.session.get(AuthSession, identity.session_id)
        assert record.confirmation_view_args == {"item_id": 1}
        assert "password" not in repr(record.confirmation_view_args)


def test_proof_is_bound_to_method_and_object(security_app):
    from app.security.step_up import action_digest

    app, calls = security_app
    identity = issue(app)
    with app.test_request_context("/sensitive/1", method="POST"):
        digest = action_digest()
    with app.app_context(), Session(db.engine) as store, store.begin():
        record = store.get(AuthSession, identity.session_id)
        record.step_up_verified_at = datetime.now(timezone.utc)
        record.step_up_action_digest = digest
    assert get(identity, "/sensitive/1").status_code == 302
    assert calls == []


def test_mutation_transaction_rechecks_revocation_before_writing(security_app):
    from app.security.sessions import authorized_transaction
    from app.models import StudentProfile
    from werkzeug.exceptions import Forbidden

    app, _ = security_app
    identity = issue(app)
    with app.app_context(), Session(db.engine) as store, store.begin():
        store.get(AuthSession, identity.session_id).revoked_at = datetime.now(
            timezone.utc
        )
    with app.test_request_context("/teacher", headers={"User-Agent": identity.ua}):
        from flask import session

        session[TOKEN_KEY] = identity.raw
        with pytest.raises(Forbidden):
            with authorized_transaction(
                "teacher", object_check=lambda actor, store: True
            ) as (store, actor):
                store.add(
                    StudentProfile(
                        student_code="STU-UNAUTHORIZED", full_name_kh="សាកល្បង"
                    )
                )
        assert db.session.query(StudentProfile).count() == 0


def test_authorized_transaction_rolls_back_domain_and_audit_on_failure(security_app):
    from app.security.sessions import authorized_transaction
    from app.models import StudentProfile
    from app.services.audit_service import log_audit
    from flask import session

    app, _ = security_app
    identity = issue(app)
    with app.test_request_context("/teacher", headers={"User-Agent": identity.ua}):
        session[TOKEN_KEY] = identity.raw
        with pytest.raises(ValueError, match="synthetic failure"):
            with authorized_transaction(
                "teacher", object_check=lambda actor, store: True
            ) as (store, actor):
                profile = StudentProfile(
                    student_code="STU-ATOMIC", full_name_kh="សាកល្បង"
                )
                store.add(profile)
                store.flush()
                log_audit(
                    actor.id,
                    "CREATE",
                    "student_profiles",
                    profile.id,
                    new_data={"student_code": profile.student_code},
                    session=store,
                )
                raise ValueError("synthetic failure")
        assert db.session.query(StudentProfile).count() == 0
        assert db.session.query(AuditLog).count() == 0


def test_future_server_clock_timestamp_is_rejected(security_app):
    app, _ = security_app
    identity = issue(app, now=datetime.now(timezone.utc) + timedelta(minutes=1))
    assert get(identity, "/teacher").location == "/login"


def test_no_redirect_loop_when_auth_handlers_absent(model_db):
    _, original, _ = model_db
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": original.config["SQLALCHEMY_DATABASE_URI"],
        }
    )

    app.view_functions.pop("auth.login")

    @app.get("/protected")
    @role_required("teacher")
    def protected():
        pytest.fail("Anonymous handler executed")

    response = app.test_client().get("/protected", headers={"Accept": "text/html"})
    assert response.status_code == 403 and "Location" not in response.headers
    with app.app_context():
        db.engine.dispose()


def test_session_record_cannot_change_identity_or_revive(security_app):
    app, _ = security_app
    identity = issue(app)
    with app.app_context(), Session(db.engine) as store:
        record = store.get(AuthSession, identity.session_id)
        record.phase = "pending_password"
        with pytest.raises(Exception, match="revoke and rotate"):
            store.commit()
        store.rollback()
        record = store.get(AuthSession, identity.session_id)
        record.revoked_at = datetime.now(timezone.utc)
        store.commit()
        record.revoked_at = None
        with pytest.raises(Exception, match="revoke and rotate"):
            store.commit()


def test_csrf_is_required_for_pending_auth_endpoints(security_app):
    app, _ = security_app
    identity = issue(app, role="academic_admin", phase="pending_mfa")
    assert (
        identity.client.post(
            "/mfa/setup", headers={"User-Agent": identity.ua}
        ).status_code
        == 400
    )


def test_public_marker_cannot_expose_mfa():
    app = create_app("testing")
    app.view_functions.pop("auth.mfa_verify")

    @app.get("/mfa", endpoint="auth.mfa_verify")
    @public
    def forbidden_mfa():
        pytest.fail("Anonymous MFA endpoint executed")

    assert app.test_client().get("/mfa").status_code == 403


def test_session_invalidation_and_audit_roll_back_together(security_app, model_db):
    app, _ = security_app
    identity = issue(app)
    cluster, _, _ = model_db
    with cluster.connect() as conn, conn.cursor() as cursor:
        cursor.execute("REVOKE INSERT ON audit_logs FROM sms_app_user")
    try:
        response = identity.client.get(
            "/teacher", headers={"User-Agent": "Changed synthetic UA"}
        )
        assert response.status_code == 503
        with app.app_context():
            assert db.session.get(AuthSession, identity.session_id).revoked_at is None
        with identity.client.session_transaction() as stored:
            assert not stored
    finally:
        cluster.run_script("apply_runtime_grants.sql")


def test_concurrent_revocation_cannot_be_undone_by_activity(security_app):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from app.security.sessions import lock_security_writes

    app, calls = security_app
    identity = issue(app)
    started = Event()

    def request_while_revoking():
        started.set()
        return get(identity, "/teacher")

    with app.app_context(), Session(db.engine) as store:
        lock_security_writes(store)
        record = store.get(AuthSession, identity.session_id, with_for_update=True)
        record.revoked_at = datetime.now(timezone.utc)
        store.flush()
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(request_while_revoking)
            assert started.wait(timeout=5)
            store.commit()
            assert future.result(timeout=10).status_code == 302
    assert calls == []
    assert get(identity, "/teacher").status_code == 302


def test_step_up_challenge_rolls_back_when_audit_fails(security_app, model_db):
    app, calls = security_app
    identity = issue(app)
    cluster, _, _ = model_db
    with cluster.connect() as conn, conn.cursor() as cursor:
        cursor.execute("REVOKE INSERT ON audit_logs FROM sms_app_user")
    try:
        assert get(identity, "/sensitive/1").status_code == 503
        with app.app_context():
            assert (
                db.session.get(AuthSession, identity.session_id).pending_action_digest
                is None
            )
        assert calls == []
    finally:
        cluster.run_script("apply_runtime_grants.sql")


def test_rotated_token_retains_original_absolute_deadline(security_app, monkeypatch):
    app, _ = security_app
    now = datetime.now(timezone.utc)
    identity = issue(app, now=now, age=3600, last_seen=now - timedelta(seconds=1))
    raw = secrets.token_urlsafe(32)
    with app.app_context(), Session(db.engine) as store, store.begin():
        original = store.get(AuthSession, identity.session_id)
        original.revoked_at = now
        rotated = AuthSession(
            user_id=identity.user_id,
            token_digest=token_digest(raw),
            phase="full",
            auth_version=original.auth_version,
            issued_at=now,
            password_verified_at=original.password_verified_at,
            last_seen_at=now,
            absolute_expires_at=original.absolute_expires_at,
            ua_fingerprint=original.ua_fingerprint,
        )
        store.add(rotated)
        store.flush()
        deadline = rotated.absolute_expires_at
    with identity.client.session_transaction() as stored:
        stored[TOKEN_KEY] = raw
    monkeypatch.setattr("app.security.sessions.now_utc", lambda: now)
    assert get(identity, "/teacher").status_code == 200
    monkeypatch.setattr("app.security.sessions.now_utc", lambda: deadline)
    assert get(identity, "/teacher").location == "/login"


def test_invalid_remember_cookie_cannot_override_valid_server_identity(security_app):
    app, _ = security_app
    identity = issue(app)
    identity.client.set_cookie("remember_token", "invalid-synthetic-remember-cookie")
    with identity.client.session_transaction() as stored:
        stored["_user_id"] = "999999"
        stored["role"] = "super_admin"
    response = get(identity, "/teacher")
    assert response.json == {"id": identity.user_id, "role": "teacher"}
    assert identity.client.get_cookie("remember_token") is None


def test_partial_server_challenge_cannot_pass_null_check(security_app):
    app, _ = security_app
    identity = issue(app)
    with app.app_context(), Session(db.engine) as store:
        record = store.get(AuthSession, identity.session_id)
        record.confirmation_endpoint = "confirm"
        record.confirmation_view_args = {"item_id": 1}
        record.challenge_expires_at = datetime.now(timezone.utc) + timedelta(minutes=1)
        with pytest.raises(Exception, match="challenge_complete"):
            store.commit()


pytest_plugins = ["tests.test_authentication"]


@pytest.mark.parametrize(
    "path",
    [
        "/admin/super/dashboard",
        "/admin/academic/dashboard",
        "/teacher/gradebooks",
        "/portal/overview",
        "/portal/reports/1.pdf",
    ],
)
def test_anonymous_production_routes_redirect_to_login(verification_client, path):
    response = verification_client.get(path, headers={"Accept": "text/html"})
    assert (response.status_code, response.location) == (302, "/login")


@pytest.mark.parametrize(
    "role", ["super_admin", "academic_admin", "teacher", "student", "parent"]
)
def test_real_login_for_each_role_writes_audit(
    auth_app, synthetic_account, verification_client, role
):
    from tests.test_authentication import HTML, sign_in

    actor = synthetic_account(role)
    client, response = sign_in(auth_app, actor, client=verification_client)
    target = {
        "super_admin": "/admin/super/dashboard",
        "academic_admin": "/admin/academic/dashboard",
    }
    if role in target:
        assert response.location == "/mfa/setup"
        with client.session_transaction() as state:
            state["mfa_verified"] = True
        blocked = client.get(target[role], headers=HTML)
        assert (blocked.status_code, blocked.location) == (302, "/mfa/setup")
    else:
        assert response.location == "/dashboard"
        assert client.get(f"/{role}/dashboard", headers=HTML).status_code == 200
    with auth_app.app.app_context(), Session(db.engine) as store:
        event = store.scalars(
            select(AuditLog).where(
                AuditLog.actor_user_id == actor.id, AuditLog.action == "LOGIN_SUCCESS"
            )
        ).one()
        assert actor.password not in repr(
            (event.before_data, event.after_data, event.source_context, event.reason)
        )
