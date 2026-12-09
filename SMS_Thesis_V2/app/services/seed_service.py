"""Atomic, repeatable synthetic bootstrap. No student records or default credentials."""

from datetime import date
from decimal import Decimal
import re
from uuid import uuid4

from sqlalchemy import select, text

from app.models import (
    User,
    GradeLevel,
    Curriculum,
    AcademicYear,
    Term,
    GradingPolicy,
    CourseProgram,
)
from app.services.audit_service import append_audit


def seed_initial(session, password_provider, *, admin_code="ADM-001"):
    """Own one fresh Session transaction. A callback keeps passwords out of CLI args.

    All bootstrap callers serialize before reading. Existing values are verified,
    never reset; a conflict or audit failure rolls back the complete increment.
    """
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{0,39}", admin_code):
        raise ValueError("Admin code must be 1–40 uppercase letters, digits or hyphens")
    created = 0
    request_id = uuid4()
    with session.begin():
        session.execute(
            text(
                "SELECT pg_advisory_xact_lock(hashtextextended('sms:seed-initial', 0))"
            )
        )
        admin = session.scalar(select(User).where(User.user_code == admin_code))
        if admin is None:
            if session.scalar(
                select(User.id).where(User.role == "super_admin").limit(1)
            ):
                raise ValueError(
                    "A super admin already exists; bootstrap cannot create another"
                )
            admin = User(
                user_code=admin_code,
                login_normalized=admin_code,
                role="super_admin",
                is_active=True,
                must_change_password=True,
            )
            admin.set_password(password_provider())
            session.add(admin)
            session.flush()
            append_audit(
                session,
                actor_user_id=admin.id,
                action="seed.created",
                target_type="users",
                target_id=admin.id,
                after_data={
                    "user_code": admin_code,
                    "role": admin.role,
                    "is_active": True,
                    "must_change_password": True,
                },
                reason="Initial local bootstrap",
                request_id=request_id,
            )
            created += 1
        elif (
            admin.role != "super_admin"
            or not admin.is_active
            or admin.deleted_at is not None
        ):
            raise ValueError("Existing bootstrap account is not an active super admin")

        def ensure(model, key, **values):
            nonlocal created
            row = session.scalar(select(model).filter_by(**key))
            expected = key | values
            if row is not None:
                if any(
                    getattr(row, field) != value for field, value in expected.items()
                ):
                    raise ValueError(
                        f"Existing {model.__tablename__} conflicts with demo seed; nothing changed"
                    )
                if hasattr(row, "is_active") and (
                    not row.is_active or row.deleted_at is not None
                ):
                    raise ValueError(
                        "Existing demo reference has been deactivated; nothing changed"
                    )
                return row
            row = model(**expected)
            session.add(row)
            session.flush()
            append_audit(
                session,
                actor_user_id=admin.id,
                action="seed.created",
                target_type=model.__tablename__,
                target_id=row.id,
                after_data=expected,
                reason="Synthetic demonstration fixture; policy unapproved",
                request_id=request_id,
            )
            created += 1
            return row

        for grade in range(1, 13):
            level = (
                "primary"
                if grade <= 6
                else "lower_secondary"
                if grade <= 9
                else "upper_secondary"
            )
            grade_row = ensure(
                GradeLevel,
                {"code": f"G{grade}"},
                name_kh=f"ថ្នាក់ទី{grade}",
                name_en=f"Grade {grade}",
                ordinal=grade,
                education_level=level,
            )
            streams = (
                ("general", "science", "social_science")
                if grade >= 11
                else ("general",)
            )
            for stream in streams:
                ensure(
                    Curriculum,
                    {
                        "grade_level_id": grade_row.id,
                        "stream": stream,
                        "curriculum_version": 1,
                    },
                    effective_date=date(2026, 1, 1),
                )
        year = ensure(
            AcademicYear,
            {"code": "DEMO-2026"},
            name="DEMO 2026 — unapproved calendar",
            start_date=date(2026, 1, 1),
            end_exclusive=date(2027, 1, 1),
            is_current=False,
            status="setup",
        )
        term = ensure(
            Term,
            {"academic_year_id": year.id, "code": "DEMO-S1"},
            name="DEMO semester 1",
            program_type="k12_khmer",
            start_date=date(2026, 1, 1),
            end_exclusive=date(2026, 7, 1),
            status="setup",
        )
        ensure(
            GradingPolicy,
            {"term_id": term.id, "policy_version": 1},
            status="draft",
            is_demo=True,
            thresholds={"A": 90, "B": 80, "C": 70, "D": 60, "E": 50, "F": 0},
            pass_threshold=Decimal("50"),
            attendance_warning_threshold=Decimal("80"),
            attendance_rules={
                "late_weight": "0.5",
                "include_excused": False,
                "edit_window_hours": 48,
            },
            missing_score_rule="block_publication",
            rounding_rule="ROUND_HALF_UP_2DP",
            tie_rule="competition",
            cohort_rule="term_end",
        )
        for code, kh, en in (
            ("ENG-L1", "ភាសាអង់គ្លេស កម្រិត១", "English Level 1"),
            ("CHN-L1", "ភាសាចិន កម្រិត១", "Chinese Level 1"),
            ("COMP-1", "កុំព្យូទ័រ កម្រិត១", "Computer Basics"),
        ):
            ensure(
                CourseProgram,
                {"code": code, "program_version": 1},
                name_kh=kh,
                name_en=en,
                is_demo=True,
            )
    return created
