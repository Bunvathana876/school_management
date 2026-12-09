"""Database-enforced cross-table and historical invariants; no service bypass."""

from datetime import date, datetime, time, timezone
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import (
    Enrollment,
    TimetableSlot,
    StudentScore,
    StudentProfile,
    AttendanceSession,
    AttendanceRecord,
    GuardianProfile,
    GuardianLink,
    User,
)


def test_valid_score_boundaries_and_state(academic_fixture):
    f = academic_fixture
    row = f.add(
        StudentScore,
        gradebook_id=f.gradebook.id,
        assessment_id=f.assessment.id,
        student_id=f.student.id,
        enrollment_id=f.enrollment.id,
        status="recorded",
        score=Decimal("0"),
        recorded_by=f.admin.id,
    )
    db.session.commit()
    row.score = Decimal("50")
    db.session.commit()
    assert row.score == Decimal("50.0000")
    row.score = Decimal("50.0001")
    with pytest.raises(Exception, match="maximum"):
        db.session.commit()
    db.session.rollback()
    row.status = "absent"
    row.score = None
    db.session.commit()
    assert row.score is None


@pytest.mark.parametrize(
    "status,score",
    [("recorded", None), ("absent", Decimal("0")), ("recorded", Decimal("-1"))],
)
def test_score_state_checks(academic_fixture, status, score):
    f = academic_fixture
    db.session.add(
        StudentScore(
            gradebook_id=f.gradebook.id,
            assessment_id=f.assessment.id,
            student_id=f.student.id,
            enrollment_id=f.enrollment.id,
            status=status,
            score=score,
            recorded_by=f.admin.id,
        )
    )
    with pytest.raises(Exception):
        db.session.commit()


def test_score_mismatched_student_and_duplicate_rejected(academic_fixture):
    f = academic_fixture
    values = dict(
        gradebook_id=f.gradebook.id,
        assessment_id=f.assessment.id,
        enrollment_id=f.enrollment.id,
        status="recorded",
        score=Decimal("25"),
        recorded_by=f.admin.id,
    )
    db.session.add(StudentScore(student_id=f.other_student.id, **values))
    with pytest.raises(Exception, match="eligibility"):
        db.session.commit()
    db.session.rollback()
    f.add(StudentScore, student_id=f.student.id, **values)
    db.session.commit()
    db.session.add(StudentScore(student_id=f.student.id, **values))
    with pytest.raises(Exception, match="uq_student_scores_student_id"):
        db.session.commit()


def test_frozen_policy_and_children_immutable(academic_fixture):
    f = academic_fixture
    for row, field, value in (
        (f.policy, "thresholds", {"A": 95, "F": 0}),
        (f.policy_subject, "coefficient", Decimal("2")),
        (f.assessment, "max_score", Decimal("60")),
    ):
        setattr(row, field, value)
        with pytest.raises(Exception, match="[Ff]rozen"):
            db.session.commit()
        db.session.rollback()


def test_submitted_book_rejects_score_edit(academic_fixture):
    f = academic_fixture
    row = f.add(
        StudentScore,
        gradebook_id=f.gradebook.id,
        assessment_id=f.assessment.id,
        student_id=f.student.id,
        enrollment_id=f.enrollment.id,
        status="recorded",
        score=Decimal("30"),
        recorded_by=f.admin.id,
    )
    f.gradebook.status = "submitted"
    f.gradebook.submitted_by = f.admin.id
    f.gradebook.submitted_at = datetime.now(timezone.utc)
    db.session.commit()
    row.score = Decimal("40")
    with pytest.raises(Exception, match="read-only"):
        db.session.commit()
    db.session.rollback()
    assert row.score == Decimal("30")


def test_attendance_unmarked_dated_and_locked_history(academic_fixture):
    f = academic_fixture
    session = f.add(
        AttendanceSession,
        timetable_slot_id=f.slot.id,
        local_date=date(2026, 1, 5),
        scheduled_end_at=datetime(2026, 1, 5, 2, tzinfo=timezone.utc),
    )
    record = f.add(
        AttendanceRecord,
        attendance_session_id=session.id,
        enrollment_id=f.enrollment.id,
    )
    db.session.commit()
    assert record.status == "unmarked"
    session.submitted_by = f.admin.id
    session.submitted_at = datetime.now(timezone.utc)
    session.status = "submitted"
    with pytest.raises(Exception, match="complete explicitly marked roster"):
        db.session.commit()
    db.session.rollback()
    record.status = "present"
    db.session.flush()
    session.submitted_by = f.admin.id
    session.submitted_at = datetime.now(timezone.utc)
    session.status = "locked"
    db.session.commit()
    record.status = "absent"
    with pytest.raises(Exception, match="draft attendance"):
        db.session.commit()
    db.session.rollback()
    assert record.status == "present"
    f.enrollment.end_exclusive = date(2026, 1, 5)
    with pytest.raises(Exception, match="historical eligibility"):
        db.session.commit()


@pytest.mark.parametrize(
    "local_date,end",
    [
        (date(2026, 1, 6), datetime(2026, 1, 6, 2, tzinfo=timezone.utc)),
        (date(2026, 1, 5), datetime(2026, 1, 5, 9, tzinfo=timezone.utc)),
        (date(2026, 7, 6), datetime(2026, 7, 6, 2, tzinfo=timezone.utc)),
    ],
)
def test_attendance_recurrence_and_utc_end(academic_fixture, local_date, end):
    f = academic_fixture
    db.session.add(
        AttendanceSession(
            timetable_slot_id=f.slot.id, local_date=local_date, scheduled_end_at=end
        )
    )
    with pytest.raises(Exception, match="Invalid attendance"):
        db.session.commit()


def test_no_overlapping_enrollment_but_boundary_adjacent_allowed(academic_fixture):
    f = academic_fixture
    f.enrollment.end_exclusive = date(2026, 2, 1)
    f.enrollment.status = "transferred"
    db.session.commit()
    values = dict(
        student_id=f.student.id,
        class_section_id=f.section.id,
        end_exclusive=date(2026, 7, 1),
        reason="Synthetic next segment",
        created_by=f.admin.id,
    )
    db.session.add(Enrollment(start_date=date(2026, 1, 31), **values))
    with pytest.raises(Exception, match="Overlapping K12"):
        db.session.commit()
    db.session.rollback()
    f.add(Enrollment, start_date=date(2026, 2, 1), **values)
    db.session.commit()
    assert db.session.query(Enrollment).count() == 2


def test_concurrent_last_seat_only_one_insert(academic_fixture):
    f = academic_fixture
    third = f.add(StudentProfile, student_code="STU-THIRD", full_name_kh="សាកល្បង៣")
    db.session.commit()
    ids = [f.other_student.id, third.id]
    section = f.section.id
    actor = f.admin.id
    engine = db.engine
    db.session.remove()
    barrier = Barrier(2)

    def worker(student_id):
        with Session(engine) as session:
            barrier.wait(timeout=10)
            try:
                session.add(
                    Enrollment(
                        student_id=student_id,
                        class_section_id=section,
                        start_date=date(2026, 1, 1),
                        end_exclusive=date(2026, 7, 1),
                        reason="Concurrent synthetic seat",
                        created_by=actor,
                    )
                )
                session.commit()
                return "created"
            except Exception as exc:
                session.rollback()
                assert "capacity exceeded" in str(exc)
                return "full"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(worker, ids))
    assert sorted(results) == ["created", "full"]
    assert db.session.query(Enrollment).count() == 2


def test_slot_overlap_rejected_adjacent_time_allowed(academic_fixture):
    f = academic_fixture
    values = dict(
        teaching_assignment_id=f.assignment.id,
        classroom_id=f.room.id,
        weekday=0,
        start_date=f.term.start_date,
        end_exclusive=f.term.end_exclusive,
    )
    db.session.add(
        TimetableSlot(start_time=time(8, 30), end_time=time(9, 30), **values)
    )
    with pytest.raises(Exception, match="Recurring"):
        db.session.commit()
    db.session.rollback()
    f.add(TimetableSlot, start_time=time(9), end_time=time(10), **values)
    db.session.commit()
    assert db.session.query(TimetableSlot).count() == 2


def test_last_super_admin_concurrent_changes(academic_fixture):
    f = academic_fixture
    f.add(
        User,
        user_code="ADM-SECOND",
        login_normalized="adm-second",
        role="super_admin",
        password_hash="unusable-test-hash",
    )
    db.session.commit()
    ids = list(db.session.scalars(select(User.id).where(User.role == "super_admin")))
    engine = db.engine
    db.session.remove()
    barrier = Barrier(2)

    def worker(user_id):
        with Session(engine) as session:
            account = session.get(User, user_id)
            barrier.wait(timeout=10)
            account.is_active = False
            try:
                session.commit()
                return "disabled"
            except Exception as exc:
                session.rollback()
                assert "Last active super admin" in str(exc)
                return "preserved"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(worker, ids)) == ["disabled", "preserved"]
    assert (
        db.session.query(User).filter_by(role="super_admin", is_active=True).count()
        == 1
    )


def test_verified_guardian_link_unique_and_revocation_preserved(academic_fixture):
    f = academic_fixture
    guardian = f.add(
        GuardianProfile, guardian_code="PAR-TEST", full_name_kh="អាណាព្យាបាលសាកល្បង"
    )
    values = dict(
        guardian_id=guardian.id,
        student_id=f.student.id,
        relationship_kh="អាណាព្យាបាល",
        status="active",
        verified_by=f.admin.id,
        verified_at=datetime.now(timezone.utc),
        verification_reference="synthetic-verification",
    )
    link = f.add(GuardianLink, **values)
    db.session.commit()
    db.session.add(GuardianLink(**values))
    with pytest.raises(Exception, match="uq_guardian_links_active_pair"):
        db.session.commit()
    db.session.rollback()
    link.status = "revoked"
    link.revoked_at = datetime.now(timezone.utc)
    db.session.commit()
    f.add(GuardianLink, **values)
    db.session.commit()
    assert db.session.query(GuardianLink).count() == 2
    link.status = "active"
    link.revoked_at = None
    with pytest.raises(Exception, match="history is immutable"):
        db.session.commit()


def test_concurrent_slot_collision_only_one_insert(academic_fixture):
    f = academic_fixture
    engine = db.engine
    assignment, room = f.assignment.id, f.room.id
    db.session.remove()
    barrier = Barrier(2)

    def worker():
        with Session(engine) as session:
            barrier.wait(timeout=10)
            session.add(
                TimetableSlot(
                    teaching_assignment_id=assignment,
                    classroom_id=room,
                    weekday=1,
                    start_time=time(10),
                    end_time=time(11),
                    start_date=date(2026, 1, 1),
                    end_exclusive=date(2026, 7, 1),
                )
            )
            try:
                session.commit()
                return "created"
            except Exception as exc:
                session.rollback()
                assert "Recurring" in str(exc)
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker) for _ in range(2)]
        assert sorted(future.result(timeout=20) for future in futures) == [
            "conflict",
            "created",
        ]


def test_intersecting_slot_dates_without_occurrence_do_not_conflict(academic_fixture):
    f = academic_fixture
    values = dict(
        teaching_assignment_id=f.assignment.id,
        classroom_id=f.room.id,
        weekday=2,
        start_time=time(10),
        end_time=time(11),
    )
    # Tuesday..Thursday and Thursday..Sunday intersect on Thursday only, not Wednesday.
    f.add(
        TimetableSlot,
        start_date=date(2026, 1, 6),
        end_exclusive=date(2026, 1, 9),
        **values,
    )
    f.add(
        TimetableSlot,
        start_date=date(2026, 1, 8),
        end_exclusive=date(2026, 1, 12),
        **values,
    )
    db.session.commit()


def test_incomplete_gradebook_cannot_submit(academic_fixture):
    f = academic_fixture
    f.gradebook.submitted_by = f.admin.id
    f.gradebook.submitted_at = datetime.now(timezone.utc)
    f.gradebook.status = "submitted"
    with pytest.raises(Exception, match="complete eligible scores"):
        db.session.commit()


def test_locked_term_blocks_operational_insert(academic_fixture):
    f = academic_fixture
    values = dict(
        student_id=f.other_student.id,
        class_section_id=f.section.id,
        start_date=date(2026, 1, 1),
        end_exclusive=date(2026, 7, 1),
        reason="Synthetic locked test",
        created_by=f.admin.id,
    )
    f.term.status = "locked"
    db.session.commit()
    db.session.add(Enrollment(**values))
    with pytest.raises(Exception, match="editable section"):
        db.session.commit()


def test_unsafe_isolation_level_cannot_skip_recheck(model_db):
    cluster, _, _ = model_db
    with cluster.connect("sms_app_user") as conn, conn.cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        with pytest.raises(Exception, match="READ COMMITTED"):
            cursor.execute(
                "INSERT INTO student_profiles(student_code,full_name_kh) VALUES ('STU-ISOLATION','Synthetic')"
            )


def test_policy_cannot_freeze_incomplete_weights(academic_fixture):
    from app.models import GradingPolicy, PolicySubject, Assessment

    f = academic_fixture
    policy = f.add(
        GradingPolicy,
        term_id=f.term.id,
        policy_version=2,
        is_demo=True,
        thresholds={"A": 90, "F": 0},
        pass_threshold=Decimal("50"),
        attendance_warning_threshold=Decimal("80"),
        attendance_rules=f.policy.attendance_rules,
        missing_score_rule="block_publication",
        rounding_rule="ROUND_HALF_UP_2DP",
        tie_rule="competition",
        cohort_rule="term_end",
    )
    offering = f.add(
        PolicySubject,
        grading_policy_id=policy.id,
        curriculum_subject_id=f.offering.id,
        coefficient=Decimal("1"),
    )
    f.add(
        Assessment,
        policy_subject_id=offering.id,
        code="PARTIAL",
        kind="quiz",
        name="Synthetic",
        local_date=date(2026, 1, 5),
        max_score=Decimal("50"),
        weight=Decimal("99.9999"),
    )
    policy.approved_by = f.admin.id
    policy.frozen_at = datetime.now(timezone.utc)
    policy.status = "frozen"
    with pytest.raises(Exception, match="totaling exactly 100"):
        db.session.commit()


def test_policy_scope_cannot_move_to_another_term(academic_fixture):
    from app.models import Term

    f = academic_fixture
    other = f.add(
        Term,
        academic_year_id=f.term.academic_year_id,
        code="DEMO-S2",
        name="Demo 2",
        start_date=date(2026, 7, 1),
        end_exclusive=date(2027, 1, 1),
    )
    db.session.commit()
    other.grading_policy_id = f.policy.id
    with pytest.raises(Exception, match="belong to this term"):
        db.session.commit()


def test_native_postgres_rejects_nonfinite_score(academic_fixture):
    f = academic_fixture
    actor, book, assessment, student, enrollment = (
        f.admin.id,
        f.gradebook.id,
        f.assessment.id,
        f.student.id,
        f.enrollment.id,
    )
    db.session.remove()
    with f.model_db[0].connect("sms_app_user") as conn, conn.cursor() as cursor:
        for value in ("NaN", "Infinity", "-Infinity"):
            with pytest.raises(Exception):
                cursor.execute(
                    "INSERT INTO student_scores(recorded_by,gradebook_id,assessment_id,student_id,enrollment_id,status,score) VALUES (%s,%s,%s,%s,%s,'recorded',%s)",
                    (actor, book, assessment, student, enrollment, value),
                )
            conn.rollback()
