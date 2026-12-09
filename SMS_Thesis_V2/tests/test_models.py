"""ORM value boundaries and PostgreSQL identity/reference checks."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.extensions import db
from app.models import User, StudentProfile, SchoolSetting
from app.models.base import ExactNumeric, UTCDateTime
from tests.test_seed_initial import seed


@pytest.mark.parametrize(
    "value", [1.0, True, "NaN", "Infinity", "-Infinity", "1.00001", "100000000", "bad"]
)
def test_exact_numeric_rejects_unsafe_input(value):
    with pytest.raises(ValueError):
        ExactNumeric(12, 4).process_bind_param(value, None)


@pytest.mark.parametrize(
    "value", [Decimal("0"), Decimal("99.9999"), "50.25", 100, None]
)
def test_exact_numeric_accepts_exact_values(value):
    actual = ExactNumeric(12, 4).process_bind_param(value, None)
    assert actual is None if value is None else actual == Decimal(value)


def test_utc_requires_timezone():
    with pytest.raises(ValueError):
        UTCDateTime().process_bind_param(datetime(2026, 1, 1), None)
    assert (
        UTCDateTime()
        .process_bind_param(datetime(2026, 1, 1, tzinfo=timezone.utc), None)
        .utcoffset()
        .total_seconds()
        == 0
    )


def test_password_hashing_and_normalized_login():
    user = User(login_normalized="  ＡＤＭ-001  ")
    assert user.login_normalized == "adm-001"
    user.set_password("Synthetic password hash test")
    assert user.password_hash.startswith("scrypt:")
    assert user.check_password("Synthetic password hash test")
    assert not user.check_password("wrong") and not user.check_password(None)
    other = User()
    other.set_password("Synthetic password hash test")
    assert other.password_hash != user.password_hash


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE users SET role='root'",
        "UPDATE users SET is_active=false",
        "UPDATE users SET mfa_enabled=true",
        "UPDATE users SET encrypted_mfa_secret=decode('0102','hex')",
        "UPDATE users SET failed_login_attempts=-1",
        "UPDATE users SET deleted_at=now()",
        "DELETE FROM users",
    ],
)
def test_user_constraints_and_last_admin(model_db, statement):
    seed(db.engine)
    with model_db[0].connect("sms_app_user") as conn, conn.cursor() as cursor:
        with pytest.raises(Exception):
            cursor.execute(statement)
    assert db.session.scalar(select(User)).is_active


def test_profiles_independent_and_role_compatible(model_db):
    seed(db.engine)
    admin = db.session.scalar(select(User))
    independent = StudentProfile(student_code="STU-2026-001", full_name_kh="សិស្សសាកល្បង")
    db.session.add(independent)
    db.session.commit()
    assert independent.user_id is None
    independent.user_id = admin.id
    with pytest.raises(Exception, match="does not match"):
        db.session.commit()
    db.session.rollback()
    assert db.session.get(StudentProfile, independent.id).user_id is None


def test_stale_profile_update_rejected(model_db):
    with Session(db.engine) as session, session.begin():
        profile = StudentProfile(student_code="STU-TEST", full_name_kh="សាកល្បង")
        session.add(profile)
    with Session(db.engine) as a, Session(db.engine) as b:
        first = a.scalar(select(StudentProfile))
        second = b.scalar(select(StudentProfile))
        first.full_name_en = "First change"
        a.commit()
        second.full_name_en = "Stale change"
        with pytest.raises(StaleDataError):
            b.commit()
    assert db.session.scalar(select(StudentProfile)).full_name_en == "First change"


def test_school_settings_are_not_academic_policy(model_db):
    seed(db.engine)
    admin = db.session.scalar(select(User))
    db.session.add(
        SchoolSetting(key="school_name_kh", value="សាលាសាកល្បង", updated_by=admin.id)
    )
    db.session.commit()
    db.session.add(
        SchoolSetting(key="grading_scale", value={"A": 90}, updated_by=admin.id)
    )
    with pytest.raises(Exception):
        db.session.commit()
    db.session.rollback()
    assert db.session.query(SchoolSetting).count() == 1


def test_year_overlap_and_term_boundary_rejected(model_db):
    seed(db.engine)
    with model_db[0].connect("sms_app_user") as conn, conn.cursor() as cursor:
        with pytest.raises(Exception, match="ex_academic_years_dates"):
            cursor.execute(
                "INSERT INTO academic_years(code,name,start_date,end_exclusive) VALUES ('OVERLAP','demo','2026-12-01','2027-02-01')"
            )
        conn.rollback()
        with pytest.raises(Exception, match="contained in its year"):
            cursor.execute(
                "INSERT INTO terms(academic_year_id,code,name,start_date,end_exclusive) SELECT id,'OUTSIDE','demo','2027-01-01','2027-04-01' FROM academic_years"
            )


def test_only_one_current_year_even_without_date_overlap(model_db):
    seed(db.engine)
    with model_db[0].connect("sms_app_user") as conn, conn.cursor() as cursor:
        cursor.execute("UPDATE academic_years SET is_current=true")
        conn.commit()
        with pytest.raises(Exception, match="uq_academic_years_current"):
            cursor.execute(
                "INSERT INTO academic_years(code,name,start_date,end_exclusive,is_current) VALUES ('NEXT','Synthetic next year','2027-01-01','2028-01-01',true)"
            )
