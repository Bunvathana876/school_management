"""Bootstrap success, repeatability, rollback, CLI secrecy and concurrent calls."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import (
    User,
    AuditLog,
    GradeLevel,
    Curriculum,
    CourseProgram,
    GradingPolicy,
    StudentProfile,
    SchoolSetting,
    Term,
)
from app.services.audit_service import append_audit
from app.services.seed_service import seed_initial


def seed(engine, password="Synthetic test passphrase only"):
    with Session(engine) as session:
        return seed_initial(session, lambda: password)


def test_seed_values_unicode_and_rerun_preserves_password(model_db):
    assert seed(db.engine) == 35
    account = db.session.scalar(select(User))
    assert account.check_password("Synthetic test passphrase only")
    assert account.must_change_password and account.role == "super_admin"
    original_hash = account.password_hash
    assert db.session.query(GradeLevel).count() == 12
    assert db.session.query(Curriculum).count() == 16
    assert db.session.query(CourseProgram).count() == 3
    assert db.session.query(StudentProfile).count() == 0
    assert db.session.query(SchoolSetting).count() == 0
    assert (
        db.session.scalar(select(GradeLevel).where(GradeLevel.code == "G1")).name_kh
        == "ថ្នាក់ទី1"
    )
    policy = db.session.scalar(select(GradingPolicy))
    assert policy.thresholds == {"A": 90, "B": 80, "C": 70, "D": 60, "E": 50, "F": 0}
    assert policy.attendance_warning_threshold == 80
    assert policy.is_demo and policy.status == "draft" and policy.frozen_at is None
    assert db.session.scalar(select(Term)).grading_policy_id is None
    assert account.created_at.utcoffset().total_seconds() == 0
    assert db.session.query(AuditLog).count() == 35
    db.session.remove()
    with Session(db.engine) as session:
        assert (
            seed_initial(session, lambda: pytest.fail("Rerun prompted for a password"))
            == 0
        )
        assert session.scalar(select(User)).password_hash == original_hash
        assert session.query(AuditLog).count() == 35


def test_conflicting_reference_rolls_back_admin_and_all_seeds(model_db):
    with Session(db.engine) as session, session.begin():
        session.add(
            GradeLevel(
                code="G12",
                name_kh="សាកល្បង",
                name_en="Conflicting demo",
                ordinal=12,
                education_level="upper_secondary",
            )
        )
    with pytest.raises(ValueError, match="conflicts with demo seed"):
        seed(db.engine)
    assert db.session.query(User).count() == 0
    assert db.session.query(AuditLog).count() == 0
    assert db.session.query(GradeLevel).count() == 1
    assert db.session.query(Curriculum).count() == 0


def test_audit_failure_rolls_back_entire_seed(model_db):
    cluster, _, _ = model_db
    with cluster.connect() as conn, conn.cursor() as cursor:
        cursor.execute("REVOKE INSERT ON audit_logs FROM sms_app_user")
    try:
        with pytest.raises(Exception, match="permission denied"):
            seed(db.engine)
        assert db.session.query(User).count() == 0
        assert db.session.query(GradeLevel).count() == 0
        assert db.session.query(AuditLog).count() == 0
    finally:
        cluster.run_script("apply_runtime_grants.sql")


def test_concurrent_seeds_create_one_account_and_audit_set(model_db):
    engine = db.engine
    barrier = Barrier(2)

    def worker():
        barrier.wait(timeout=10)
        return seed(engine)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker) for _ in range(2)]
        assert sorted(f.result(timeout=20) for f in futures) == [0, 35]
    assert db.session.query(User).count() == 1
    assert db.session.query(AuditLog).count() == 35


def test_cli_hidden_prompt_and_no_overwrite(model_db):
    _, app, _ = model_db
    runner = app.test_cli_runner()
    password = "Synthetic CLI test passphrase"
    result = runner.invoke(
        args=["seed-initial"], input=password + "\n" + password + "\n"
    )
    assert result.exit_code == 0, result.output
    assert password not in result.output
    assert "DEMO" in result.output
    result = runner.invoke(args=["seed-initial"])
    assert result.exit_code == 0 and "Created 0 records" in result.output
    assert "password" not in result.output.lower()
    app.config["SMS_ENV"] = "production"
    try:
        result = runner.invoke(args=["seed-initial"])
        assert result.exit_code != 0 and "disabled in production" in result.output
    finally:
        app.config["SMS_ENV"] = "testing"


@pytest.mark.parametrize("password", ["", "short", "x" * 257])
def test_bad_seed_password_creates_nothing(model_db, password):
    with pytest.raises(ValueError, match="Password"):
        seed(db.engine, password)
    assert db.session.query(User).count() == 0


def test_bootstrap_cannot_create_second_admin(model_db):
    seed(db.engine)
    with Session(db.engine) as session:
        with pytest.raises(ValueError, match="already exists"):
            seed_initial(
                session, lambda: pytest.fail("Must not prompt"), admin_code="ADM-002"
            )
    assert db.session.query(User).count() == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"password_hash": "synthetic-secret"},
        {"role": {"token": "synthetic-secret"}},
        {"email": "example.invalid"},
    ],
)
def test_audit_allowlist_rejects_secrets_and_unknown_fields(payload):
    with Session() as session, pytest.raises(ValueError):
        append_audit(
            session,
            actor_user_id=None,
            action="seed.created",
            target_type="users",
            target_id=1,
            after_data=payload,
            reason="Synthetic test",
            request_id=uuid4(),
        )


def test_audit_payloads_never_include_credentials(model_db):
    seed(db.engine)
    rows = db.session.scalars(select(AuditLog)).all()
    encoded = repr([(r.before_data, r.after_data, r.source_context) for r in rows])
    assert "Synthetic test passphrase" not in encoded and "scrypt:" not in encoded
    assert "password_hash" not in encoded and "encrypted_mfa_secret" not in encoded
    with model_db[0].connect("sms_app_user") as conn, conn.cursor() as cursor:
        for statement in (
            "UPDATE audit_logs SET reason=reason",
            "DELETE FROM audit_logs",
            "TRUNCATE audit_logs",
        ):
            with pytest.raises(Exception, match="permission denied"):
                cursor.execute(statement)
            conn.rollback()
