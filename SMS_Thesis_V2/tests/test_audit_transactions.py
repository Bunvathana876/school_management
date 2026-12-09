"""Atomic domain audit, independent denied events and cross-worker rate bounds."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from decimal import Decimal
from threading import Barrier

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import AuditLog, StudentProfile
from app.services.audit_service import log_audit, record_security_event, _safe_json


def test_clean_json_dates_decimals_are_exact():
    value = _safe_json(
        {
            "d": date(2026, 1, 1),
            "t": datetime(2026, 1, 1, tzinfo=timezone.utc),
            "score": Decimal("99.1234"),
        }
    )
    assert value == {
        "d": "2026-01-01",
        "t": "2026-01-01T00:00:00+00:00",
        "score": "99.1234",
    }


@pytest.mark.parametrize(
    "payload",
    [
        {"password_hash": "synthetic"},
        {"nested": {"csrf-token": "synthetic"}},
        {"totp_code": "123456"},
        {"value": Decimal("NaN")},
        {"value": float("inf")},
        {"value": datetime(2026, 1, 1)},
    ],
)
def test_audit_rejects_secrets_nonfinite_and_naive_values(payload):
    with pytest.raises(ValueError):
        _safe_json(payload)


def test_domain_and_audit_commit_together(model_db):
    with Session(db.engine) as store, store.begin():
        profile = StudentProfile(student_code="STU-AUDIT", full_name_kh="សាកល្បង")
        store.add(profile)
        store.flush()
        log_audit(
            None,
            "CREATE",
            "student_profiles",
            profile.id,
            new_data={"student_code": profile.student_code},
            session=store,
        )
        assert db.session.query(StudentProfile).count() == 0
        assert db.session.query(AuditLog).count() == 0
    assert db.session.query(StudentProfile).count() == 1
    assert db.session.query(AuditLog).count() == 1


def test_audit_failure_rolls_back_domain_write(model_db):
    cluster, _, _ = model_db
    with cluster.connect() as conn, conn.cursor() as cursor:
        cursor.execute("REVOKE INSERT ON audit_logs FROM sms_app_user")
    try:
        with pytest.raises(Exception, match="permission denied"):
            with Session(db.engine) as store, store.begin():
                profile = StudentProfile(
                    student_code="STU-ROLLBACK", full_name_kh="សាកល្បង"
                )
                store.add(profile)
                store.flush()
                log_audit(
                    None,
                    "CREATE",
                    "student_profiles",
                    profile.id,
                    new_data={"student_code": profile.student_code},
                    session=store,
                )
        assert db.session.query(StudentProfile).count() == 0
    finally:
        cluster.run_script("apply_runtime_grants.sql")


def test_failed_domain_transaction_does_not_erase_denial(model_db):
    _, app, _ = model_db
    with app.test_request_context(
        "/denied?token=synthetic", headers={"User-Agent": "Sensitive test UA"}
    ):
        db.session.add(
            StudentProfile(student_code="STU-UNCOMMITTED", full_name_kh="សាកល្បង")
        )
        record_security_event("AUTHORIZATION_DENIED", reason_code="object")
        db.session.rollback()
    assert db.session.query(StudentProfile).count() == 0
    event = db.session.scalar(select(AuditLog))
    assert event.action == "AUTHORIZATION_DENIED"
    assert "Sensitive test UA" not in repr(event.source_context)
    assert "token=synthetic" not in repr(event.source_context)


def test_denied_audit_rate_limit_is_shared_between_connections(model_db):
    _, app, _ = model_db
    barrier = Barrier(8)

    def worker():
        with app.test_request_context(
            "/probe", environ_base={"REMOTE_ADDR": "192.0.2.20"}
        ):
            barrier.wait(timeout=10)
            return record_security_event("AUTHORIZATION_DENIED", reason_code="role")

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(worker) for _ in range(8)]
        assert sum(f.result(timeout=20) for f in futures) == 5
    assert db.session.query(AuditLog).count() == 5


def test_default_log_audit_does_not_commit_caller(model_db):
    log_audit(None, "READ", "users", None, new_data={"role": "teacher"})
    db.session.rollback()
    assert db.session.query(AuditLog).count() == 0
