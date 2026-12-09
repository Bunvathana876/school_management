"""Stage 4: real PostgreSQL administration, proof, recovery and history tests."""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pyotp
import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import (
    ActivationToken,
    AdminAction,
    AuditLog,
    StudentProfile,
    TeacherProfile,
    User,
)
from app.services import identity_service as identity
from tests.test_authentication import (
    HTML,
    account,
    csrf,
    enrolled,
    post,
    sign_in,
)

pytest_plugins = ["tests.test_authentication"]

ROOT = "/admin/super"


@pytest.fixture
def admin_env(auth_app, monkeypatch):
    env = auth_app
    monkeypatch.setattr("app.blueprints.admin_super.now_utc", lambda: env.now[0])
    admin, client, secret = enrolled(env)
    return SimpleNamespace(env=env, admin=admin, client=client, secret=secret)


def version(env, user_id):
    with env.app.app_context(), Session(db.engine) as store:
        return store.get(User, user_id).auth_version


def prepare(ctx, kind="create_user", target=None, **changes):
    if kind == "create_user":
        path, data = (
            ROOT + "/users/new",
            {"role": "teacher", "login_email": "", "verified": "y"},
        )
    elif kind == "update_user":
        path = f"{ROOT}/users/{target.id}/edit"
        data = {
            "role": "teacher",
            "is_active": "true",
            "reason": "role_correction",
            "expected_version": version(ctx.env, target.id),
        }
    else:
        path = f"{ROOT}/users/{target.id}/reset-password"
        data = {"verified": "y", "expected_version": version(ctx.env, target.id)}
    data.update(changes)
    return post(ctx.client, path, data)


def prove(ctx, confirmation):
    response = ctx.client.get(confirmation, headers=HTML)
    assert response.status_code == 302 and response.location == "/step-up"
    ctx.env.now[0] += timedelta(seconds=31)
    result = post(
        ctx.client,
        "/step-up",
        {
            "password": ctx.admin.password,
            "code": pyotp.TOTP(ctx.secret).at(ctx.env.now[0]),
        },
    )
    assert result.status_code == 303 and result.location == confirmation
    return csrf(ctx.client, confirmation)


def execute(ctx, response):
    assert response.status_code == 303
    confirmation = response.location
    nonce = prove(ctx, confirmation)
    return ctx.client.post(
        confirmation, data={"csrf_token": nonce, "confirmed": "y"}, headers=HTML
    ), confirmation


def create(ctx, role="teacher"):
    response, confirmation = execute(ctx, prepare(ctx, role=role))
    assert response.status_code == 200
    password = re.search(
        r'id="temporary-password"[^>]*>([^<]+)</code>', response.text
    ).group(1)
    with ctx.env.app.app_context(), Session(db.engine) as store:
        user = store.scalar(
            select(User).where(User.id != ctx.admin.id).order_by(User.id.desc())
        )
        result = SimpleNamespace(id=user.id, code=user.user_code, password=password)
    return result, response, confirmation


@pytest.mark.parametrize(
    "role,prefix",
    [
        ("super_admin", "ADM-"),
        ("academic_admin", "ADM-"),
        ("teacher", "TCH-"),
        ("student", "STU-"),
        ("parent", "PAR-"),
    ],
)
def test_create_codes_one_time_screen_and_audit(admin_env, role, prefix):
    ctx = admin_env
    user, response, confirmation = create(ctx, role)
    assert user.code.startswith(prefix)
    assert response.headers["Cache-Control"] == "no-store"
    with ctx.env.app.app_context(), Session(db.engine) as store:
        row = store.get(User, user.id)
        credential = store.scalar(
            select(ActivationToken).where(ActivationToken.user_id == user.id)
        )
        assert row.must_change_password and row.check_password(user.password)
        assert (
            credential.token_digest != user.password
            and credential.expires_at - credential.created_at == timedelta(hours=24)
        )
        event = store.scalar(select(AuditLog).where(AuditLog.action == "USER_CREATED"))
        assert event.actor_user_id == ctx.admin.id and event.after_data["role"] == role
        assert user.password not in repr(event.__dict__)
        assert store.query(StudentProfile).count() == 0
    page = ctx.client.get(confirmation, headers=HTML)
    assert page.status_code == 409 and user.password not in page.text
    duplicate = ctx.client.post(
        confirmation,
        data={"csrf_token": csrf(ctx.client, ROOT + "/users"), "confirmed": "y"},
    )
    assert duplicate.status_code == 409 and user.password not in duplicate.text
    with ctx.client.session_transaction() as browser:
        assert user.password not in repr(dict(browser))


def test_create_requires_fresh_proof_and_explicit_confirmation(admin_env):
    ctx = admin_env
    response = prepare(ctx, role="super_admin")
    confirmation = response.location
    assert (
        ctx.client.post(
            confirmation,
            data={"csrf_token": csrf(ctx.client, ROOT + "/users"), "confirmed": "y"},
            headers=HTML,
        ).status_code
        == 403
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(User).count() == 1
    nonce = prove(ctx, confirmation)
    assert ctx.client.post(confirmation, data={"csrf_token": nonce}).status_code == 422
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(User).count() == 1
    # Posted role and target values cannot alter the immutable proposal.
    response = ctx.client.post(
        confirmation,
        data={
            "csrf_token": nonce,
            "confirmed": "y",
            "role": "student",
            "target_user_id": "999",
        },
    )
    assert response.status_code == 200
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert (
            store.scalar(select(User.role).where(User.id != ctx.admin.id))
            == "super_admin"
        )


def test_temporary_login_is_single_use_then_password_replacement(admin_env):
    user, _, _ = create(admin_env)
    client, response = sign_in(admin_env.env, user)
    assert response.location == "/change-password"
    assert sign_in(admin_env.env, user)[1].status_code == 401
    new_password = user.password + "Changed1"
    assert (
        post(
            client,
            "/change-password",
            {
                "current_password": user.password,
                "new_password": new_password,
                "confirm_password": new_password,
            },
        ).status_code
        == 303
    )
    user.password = new_password
    assert sign_in(admin_env.env, user)[1].location == "/dashboard"


def test_temporary_credential_expiry_exact_boundary(admin_env):
    user, _, _ = create(admin_env)
    admin_env.env.now[0] += timedelta(hours=24)
    assert sign_in(admin_env.env, user)[1].status_code == 401


def test_two_workers_cannot_consume_temporary_password_twice(admin_env):
    ctx = admin_env
    user, _, _ = create(ctx)
    clients = [ctx.env.app.test_client() for _ in range(2)]
    tokens = [csrf(c) for c in clients]

    def attempt(i):
        return (
            clients[i]
            .post(
                "/login",
                data={
                    "identifier": user.code,
                    "password": user.password,
                    "csrf_token": tokens[i],
                },
            )
            .status_code
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, range(2))) == [303, 401]


def test_names_filters_pagination_and_profile_minimization(admin_env):
    ctx = admin_env
    target = account(ctx.env, "student")
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.add(
            StudentProfile(
                user_id=target.id,
                student_code="PROFILE-ONLY",
                full_name_kh="សុខ សុភា",
                full_name_en="Synthetic Student",
                date_of_birth=date(2010, 1, 2),
                gender="Private example",
            )
        )
        store.add(
            StudentProfile(
                student_code="ORPHAN-PRIVATE",
                full_name_kh="ព័ត៌មានឯកជន",
                full_name_en="Unlinked hidden identity",
            )
        )
        for i in range(28):
            store.add(
                User(
                    user_code=f"PAGE-{i:03d}",
                    login_normalized=f"page-{i:03d}",
                    role="parent",
                    password_hash="unusable-test-hash",
                    is_active=i != 0,
                )
            )
    page = ctx.client.get(ROOT + "/users?q=សុខ&role=student&is_active=true")
    assert (
        page.status_code == 200 and target.code in page.text and "សុខ សុភា" in page.text
    )
    assert "2010-01-02" not in page.text and "Private example" not in page.text
    assert (
        "ORPHAN-PRIVATE" not in page.text
        and "Unlinked hidden identity" not in page.text
    )
    assert target.code in ctx.client.get(ROOT + "/users?q=Synthetic%20Student").text
    assert (
        "1 matching account"
        in ctx.client.get(ROOT + "/users?role=parent&is_active=false").text
    )
    page = ctx.client.get(ROOT + "/users?role=parent&page=1")
    assert "Page 1 of 2" in page.text and "PAGE-027" not in page.text
    assert "PAGE-027" in ctx.client.get(ROOT + "/users?role=parent&page=2").text
    for query in (
        "role=root",
        "is_active=banana",
        "page=0",
        "page=no",
        "q=" + "x" * 101,
    ):
        assert ctx.client.get(ROOT + "/users?" + query).status_code == 422
    assert "0 matching accounts" in ctx.client.get(ROOT + "/users?q=%25").text


def test_soft_disable_reactivate_preserves_school_profile_and_revokes_sessions(
    admin_env,
):
    ctx = admin_env
    user = account(ctx.env)
    target_client, _ = sign_in(ctx.env, user)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.add(
            TeacherProfile(
                teacher_code="PROFILE-TEST", user_id=user.id, full_name_kh="គ្រូសាកល្បង"
            )
        )
    response, _ = execute(
        ctx, prepare(ctx, "update_user", user, is_active="false", reason="departure")
    )
    assert response.status_code == 200
    assert target_client.get("/dashboard", headers=HTML).location == "/login"
    with ctx.env.app.app_context(), Session(db.engine) as store:
        row = store.get(User, user.id)
        assert not row.is_active and row.deleted_at is not None
        assert store.query(TeacherProfile).one().user_id == row.id
        event = store.scalar(select(AuditLog).where(AuditLog.action == "USER_UPDATED"))
        assert (
            event.before_data["is_active"] is True
            and event.after_data["is_active"] is False
        )
    response, _ = execute(
        ctx, prepare(ctx, "update_user", user, is_active="true", reason="reactivation")
    )
    assert response.status_code == 200
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.get(User, user.id).deleted_at is None


def test_last_admin_and_linked_role_conversion_denied(admin_env):
    ctx = admin_env
    assert prepare(ctx, "update_user", ctx.admin, role="teacher").status_code == 409
    assert (
        prepare(
            ctx, "update_user", ctx.admin, role="super_admin", is_active="false"
        ).status_code
        == 409
    )
    user = account(ctx.env)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.add(
            TeacherProfile(
                teacher_code="LINKED", user_id=user.id, full_name_kh="គ្រូសាកល្បង"
            )
        )
    assert prepare(ctx, "update_user", user, role="parent").status_code == 422


def test_role_change_revokes_and_stale_proposal_is_rejected(admin_env):
    ctx = admin_env
    user = account(ctx.env)
    client, _ = sign_in(ctx.env, user)
    proposal = prepare(ctx, "update_user", user, role="parent")
    nonce = prove(ctx, proposal.location)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(User, user.id).set_password("Synthetic changed elsewhere 42")
    assert (
        ctx.client.post(
            proposal.location, data={"csrf_token": nonce, "confirmed": "y"}
        ).status_code
        == 409
    )
    response, _ = execute(ctx, prepare(ctx, "update_user", user, role="parent"))
    assert response.status_code == 200
    assert client.get("/dashboard", headers=HTML).location == "/login"


def test_password_reset_revokes_sessions_and_preserves_mfa(admin_env):
    ctx = admin_env
    user, client, secret = enrolled(ctx.env, "academic_admin")
    response, _ = execute(ctx, prepare(ctx, "reset_password", user))
    assert response.status_code == 200
    temporary = re.search(
        r'id="temporary-password"[^>]*>([^<]+)</code>', response.text
    ).group(1)
    assert client.get("/dashboard", headers=HTML).location == "/login"
    assert sign_in(ctx.env, user)[1].status_code == 401
    user.password = temporary
    fresh, result = sign_in(ctx.env, user)
    assert result.location == "/change-password"
    next_password = temporary + "Different2"
    assert (
        post(
            fresh,
            "/change-password",
            {
                "current_password": temporary,
                "new_password": next_password,
                "confirm_password": next_password,
            },
        ).location
        == "/mfa/verify"
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        row = store.get(User, user.id)
        assert row.mfa_enabled
        assert (
            identity._decrypt(
                row.encrypted_mfa_secret, row.mfa_key_version, f"user:{row.id}"
            )
            == secret
        )
    assert prepare(ctx, "reset_password", ctx.admin).status_code == 422


def test_revoked_temporary_password_cannot_become_regular_after_role_change(admin_env):
    ctx = admin_env
    user, _, _ = create(ctx)
    response, _ = execute(ctx, prepare(ctx, "update_user", user, role="parent"))
    assert response.status_code == 200
    assert sign_in(ctx.env, user)[1].status_code == 401


@pytest.mark.parametrize("role", ["academic_admin", "teacher", "student", "parent"])
def test_wrong_roles_cannot_reach_any_super_route(auth_app, role):
    if role == "academic_admin":
        _, client, _ = enrolled(auth_app, role)
    else:
        client, _ = sign_in(auth_app, account(auth_app, role))
    token_value = csrf(client, "/change-password")
    for path in (
        "/dashboard",
        "/users",
        "/users/new",
        "/users/1/edit",
        "/users/1/reset-password",
        "/actions/1/confirm",
        "/audit-logs",
        "/settings",
    ):
        assert client.get(ROOT + path).status_code == 403
    for path in (
        "/users/new",
        "/users/1/edit",
        "/users/1/reset-password",
        "/actions/1/confirm",
        "/settings",
    ):
        assert (
            client.post(ROOT + path, data={"csrf_token": token_value}).status_code
            == 403
        )


def test_super_admin_cannot_manage_academic_settings_or_mutate_audit(admin_env):
    client = admin_env.client
    assert client.get(ROOT + "/settings").status_code == 403
    assert (
        client.post(
            ROOT + "/settings",
            data={"csrf_token": csrf(client, ROOT + "/users"), "threshold": "50"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            ROOT + "/audit-logs", data={"csrf_token": csrf(client, ROOT + "/users")}
        ).status_code
        == 405
    )


def test_object_proposals_are_owned_and_proof_not_transferable(admin_env):
    ctx = admin_env
    first = prepare(ctx).location
    second = prepare(ctx, role="student").location
    nonce = prove(ctx, first)
    assert (
        ctx.client.post(
            second, data={"csrf_token": nonce, "confirmed": "y"}
        ).status_code
        == 403
    )
    _other, client, _secret = enrolled(ctx.env)
    assert client.get(first, headers=HTML).status_code == 403
    assert client.get(ROOT + "/users/999999/edit", headers=HTML).status_code == 403


def test_audit_filter_redaction_escape_and_local_date_boundaries(admin_env):
    ctx = admin_env
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        for timestamp in (
            datetime(2026, 1, 1, 16, 59, 59, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 17, tzinfo=timezone.utc),
            datetime(2026, 1, 2, 16, 59, 59, tzinfo=timezone.utc),
            datetime(2026, 1, 2, 17, tzinfo=timezone.utc),
        ):
            store.add(
                AuditLog(
                    actor_user_id=ctx.admin.id,
                    action="USER_UPDATED",
                    target_type="users",
                    target_id=str(ctx.admin.id),
                    before_data={
                        "password": "NEVER_SHOW_SECRET",
                        "nested": {"token": "ALSO_SECRET"},
                    },
                    after_data={"role": "teacher"},
                    reason="UNREVIEWED_PRIVATE_REASON",
                    request_id=uuid4(),
                    source_context={},
                    created_at=timestamp,
                )
            )
        store.add(
            AuditLog(
                actor_user_id=ctx.admin.id,
                action="UPDATE",
                target_type="student_scores",
                before_data={"score": "ACADEMIC_PRIVATE_VALUE"},
                after_data={"score": "NEW_PRIVATE_VALUE"},
                reason="Private academic narrative",
                request_id=uuid4(),
                source_context={},
            )
        )
    page = ctx.client.get(
        ROOT
        + f"/audit-logs?actor={ctx.admin.code}&action=USER_UPDATED&target_table=users&date_from=2026-01-02&date_to=2026-01-02"
    )
    assert page.status_code == 200 and "2 matching events" in page.text
    assert "NEVER_SHOW_SECRET" not in page.text and "ALSO_SECRET" not in page.text
    assert "UNREVIEWED_PRIVATE_REASON" not in page.text
    academic = ctx.client.get(ROOT + "/audit-logs?target_table=student_scores")
    assert (
        "ACADEMIC_PRIVATE_VALUE" not in academic.text
        and "Private academic narrative" not in academic.text
    )
    assert "Academic or unreviewed payload" in academic.text
    for query in (
        "date_from=invalid",
        "date_from=2026-02-01&date_to=2026-01-01",
        "page=0",
        "action=%3Cscript%3E",
    ):
        assert ctx.client.get(ROOT + "/audit-logs?" + query).status_code == 422
    assert ctx.client.get(ROOT + "/audit-logs?date_to=9999-12-31").status_code == 400


@pytest.mark.parametrize("kind", ["create_user", "update_user", "reset_password"])
def test_account_write_and_proposal_execution_roll_back_if_audit_fails(admin_env, kind):
    ctx = admin_env
    target = account(ctx.env)
    response = prepare(
        ctx, kind, target, **({"role": "parent"} if kind == "update_user" else {})
    )
    nonce = prove(ctx, response.location)
    with ctx.env.app.app_context(), Session(db.engine) as store:
        initial = store.get(User, target.id)
        old = (initial.password_hash, initial.auth_version, initial.role)
        count = store.query(User).count()
    cluster = ctx.env.model_db[0]
    with cluster.connect() as conn, conn.cursor() as cur:
        cur.execute("REVOKE INSERT ON audit_logs FROM sms_app_user")
    try:
        assert (
            ctx.client.post(
                response.location, data={"csrf_token": nonce, "confirmed": "y"}
            ).status_code
            == 503
        )
    finally:
        with cluster.connect() as conn, conn.cursor() as cur:
            cur.execute("GRANT INSERT ON audit_logs TO sms_app_user")
    with ctx.env.app.app_context(), Session(db.engine) as store:
        initial = store.get(User, target.id)
        assert old == (initial.password_hash, initial.auth_version, initial.role)
        assert store.query(User).count() == count
        assert store.query(ActivationToken).count() == 0
        assert store.query(AdminAction).one().executed_at is None


def test_immutable_proposals_and_credential_history_at_runtime_role(admin_env):
    ctx = admin_env
    _user, _, _ = create(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store:
        with pytest.raises(Exception, match="immutable"):
            store.execute(text("UPDATE admin_actions SET payload='{}'"))
            store.commit()
        store.rollback()
        with pytest.raises(Exception, match="cannot be changed"):
            store.execute(
                text(
                    "UPDATE activation_tokens SET expires_at=expires_at + interval '1 second'"
                )
            )
            store.commit()
        store.rollback()
        with pytest.raises(Exception, match="permission denied"):
            store.execute(text("DELETE FROM activation_tokens"))
            store.commit()


def test_pending_mfa_and_csrf_cannot_prepare_actions(auth_app):
    user = account(auth_app, "super_admin")
    client, _ = sign_in(auth_app, user)
    assert client.get(ROOT + "/users", headers=HTML).location == "/mfa/setup"
    assert client.post(ROOT + "/users/new").status_code == 400
    assert (
        client.post(
            ROOT + "/users/new",
            data={
                "csrf_token": csrf(client, "/mfa/setup"),
                "role": "super_admin",
                "verified": "y",
            },
        ).status_code
        == 403
    )


def test_concurrent_last_admin_deactivations_leave_one_survivor(admin_env):
    first = admin_env
    other, client, secret = enrolled(first.env)
    second = SimpleNamespace(env=first.env, admin=other, client=client, secret=secret)
    proposals = [
        prepare(
            c,
            "update_user",
            c.admin,
            role="super_admin",
            is_active="false",
            reason="suspension",
        )
        for c in (first, second)
    ]
    nonces = [prove(c, r.location) for c, r in zip((first, second), proposals)]

    def run(i):
        ctx = (first, second)[i]
        return ctx.client.post(
            proposals[i].location, data={"csrf_token": nonces[i], "confirmed": "y"}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(run, range(2))) == [303, 409]
    with first.env.app.app_context(), Session(db.engine) as store:
        assert (
            store.query(User).filter_by(role="super_admin", is_active=True).count() == 1
        )


def test_concurrent_allocations_are_unique_and_preserve_previous_codes(admin_env):
    first = admin_env
    other, client, secret = enrolled(first.env)
    second = SimpleNamespace(env=first.env, admin=other, client=client, secret=secret)
    with first.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.add(
            User(
                user_code="TCH-009",
                login_normalized="tch-009",
                role="teacher",
                is_active=False,
                deleted_at=first.env.now[0],
                password_hash="unusable",
            )
        )
    proposals = [prepare(c) for c in (first, second)]
    nonces = [prove(c, r.location) for c, r in zip((first, second), proposals)]

    def run(i):
        return (
            (first, second)[i]
            .client.post(
                proposals[i].location, data={"csrf_token": nonces[i], "confirmed": "y"}
            )
            .status_code
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(run, range(2))) == [200, 200]
    with first.env.app.app_context(), Session(db.engine) as store:
        assert list(
            store.scalars(
                select(User.user_code)
                .where(User.role == "teacher")
                .order_by(User.user_code)
            )
        ) == ["TCH-009", "TCH-010", "TCH-011"]


def test_student_code_uses_phnom_penh_year(admin_env):
    with admin_env.env.app.app_context(), Session(db.engine) as store:
        assert identity._next_user_code(
            store, "student", datetime(2026, 12, 31, 16, 59, tzinfo=timezone.utc)
        ).startswith("STU-2026-")
        assert identity._next_user_code(
            store, "student", datetime(2026, 12, 31, 17, tzinfo=timezone.utc)
        ).startswith("STU-2027-")


def test_expired_proposal_cannot_execute_even_after_new_proof(admin_env):
    ctx = admin_env
    response = prepare(ctx)
    nonce = prove(ctx, response.location)
    ctx.env.now[0] += timedelta(minutes=10)
    # Fresh proof cannot extend the immutable proposal's lifetime.
    assert (
        ctx.client.post(
            response.location, data={"csrf_token": nonce, "confirmed": "y"}
        ).status_code
        == 403
    )
    assert ctx.client.get(response.location, headers=HTML).location == "/step-up"
    ctx.env.now[0] += timedelta(seconds=31)
    assert (
        post(
            ctx.client,
            "/step-up",
            {
                "password": ctx.admin.password,
                "code": pyotp.TOTP(ctx.secret).at(ctx.env.now[0]),
            },
        ).status_code
        == 303
    )
    assert ctx.client.get(response.location).status_code == 409
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(User).count() == 1


def test_create_email_collision_and_missing_verification_are_rejected(admin_env):
    ctx = admin_env
    account(ctx.env, email="already@example.invalid")
    assert prepare(ctx, login_email="Already@Example.Invalid").status_code == 409
    assert prepare(ctx, verified="").status_code == 422
    assert prepare(ctx, role="root").status_code == 422
    # Casefold expansion must not exceed the account column's canonical limit.
    assert prepare(ctx, login_email="ß" * 125 + "@example.invalid").status_code == 400


def test_temporary_consumption_rolls_back_when_login_audit_fails(admin_env):
    ctx = admin_env
    user, _, _ = create(ctx)
    client = ctx.env.app.test_client()
    nonce = csrf(client)
    cluster = ctx.env.model_db[0]
    with cluster.connect() as conn, conn.cursor() as cur:
        cur.execute("REVOKE INSERT ON audit_logs FROM sms_app_user")
    try:
        assert (
            client.post(
                "/login",
                data={
                    "identifier": user.code,
                    "password": user.password,
                    "csrf_token": nonce,
                },
            ).status_code
            == 503
        )
    finally:
        with cluster.connect() as conn, conn.cursor() as cur:
            cur.execute("GRANT INSERT ON audit_logs TO sms_app_user")
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert (
            store.scalar(
                select(ActivationToken).where(ActivationToken.user_id == user.id)
            ).consumed_at
            is None
        )
    assert sign_in(ctx.env, user)[1].status_code == 303
