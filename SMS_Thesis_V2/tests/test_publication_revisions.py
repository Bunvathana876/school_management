"""Real PostgreSQL initial publication, stale review and immutable snapshots."""

import re
from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pyotp
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import (
    Assessment,
    AttendanceRecord,
    AttendanceSession,
    ClassSection,
    CurriculumSubject,
    Enrollment,
    Gradebook,
    PolicySubject,
    ResultPublication,
    StudentProfile,
    StudentScore,
    TeacherProfile,
    TeachingAssignment,
    Term,
    TermResult,
    TimetableSlot,
)
from app.services import attendance_service as attendance
from tests.test_admin_academic import prove
from tests.test_authentication import HTML, csrf, post, sign_in
from tests.test_grading_workflow import ctx as grading_context

pytest_plugins = ["tests.test_authentication"]
ADMIN = "/admin/academic"


@pytest.fixture
def ctx(auth_app):
    env = auth_app
    actual = env.now[0]
    # Build existing fixtures in a past school term; DB clock remains real UTC.
    env.now[0] = actual - timedelta(days=90)
    ctx = grading_context.__wrapped__(env)
    env.now[0] = actual
    ctx.admin_client, response = sign_in(env, ctx.admin)
    assert response.location == "/mfa/verify"
    assert (
        post(
            ctx.admin_client, "/mfa/verify", {"code": pyotp.TOTP(ctx.secret).at(actual)}
        ).status_code
        == 303
    )
    ctx.client, _ = sign_in(env, ctx.teacher)
    ctx.proof = SimpleNamespace(
        env=env, client=ctx.admin_client, user=ctx.admin, secret=ctx.secret
    )
    with env.app.app_context(), Session(db.engine) as store, store.begin():
        term = store.get(Term, ctx.ids.term)
        sections = store.scalars(select(ClassSection)).all()
        for section in sections:
            for cs in store.scalars(
                select(CurriculumSubject).where(
                    CurriculumSubject.curriculum_id == section.curriculum_id
                )
            ).all():
                assignment = store.scalar(
                    select(TeachingAssignment).where(
                        TeachingAssignment.class_section_id == section.id,
                        TeachingAssignment.curriculum_subject_id == cs.id,
                    )
                )
                if assignment is None:
                    assignment = TeachingAssignment(
                        teacher_id=store.scalar(select(TeacherProfile.id).limit(1)),
                        class_section_id=section.id,
                        curriculum_subject_id=cs.id,
                        start_date=term.start_date,
                        end_exclusive=term.end_exclusive,
                    )
                    store.add(assignment)
                    store.flush()
                    store.add(
                        Gradebook(
                            teaching_assignment_id=assignment.id,
                            grading_policy_id=ctx.policy,
                        )
                    )
                    store.flush()
        for book in store.scalars(select(Gradebook)).all():
            assignment = store.get(TeachingAssignment, book.teaching_assignment_id)
            teacher = store.get(TeacherProfile, assignment.teacher_id)
            exams = store.scalars(
                select(Assessment)
                .join(PolicySubject)
                .where(
                    PolicySubject.grading_policy_id == ctx.policy,
                    PolicySubject.curriculum_subject_id
                    == assignment.curriculum_subject_id,
                )
            ).all()
            for exam in exams:
                for placement in store.scalars(
                    select(Enrollment).where(
                        Enrollment.class_section_id == assignment.class_section_id,
                        Enrollment.start_date <= exam.local_date,
                        Enrollment.end_exclusive > exam.local_date,
                    )
                ).all():
                    store.add(
                        StudentScore(
                            gradebook_id=book.id,
                            assessment_id=exam.id,
                            student_id=placement.student_id,
                            enrollment_id=placement.id,
                            status="recorded",
                            score=(exam.max_score * Decimal("0.8")).quantize(
                                Decimal(".0001")
                            ),
                            recorded_by=teacher.user_id,
                        )
                    )
            store.flush()
            book.status = "submitted"
            book.submitted_by = teacher.user_id
            book.submitted_at = actual
            store.flush()
            book.status = "approved"
            book.reviewed_by = ctx.admin.id
            book.reviewed_at = actual
            store.flush()
        for slot in store.scalars(select(TimetableSlot)).all():
            assignment = store.get(TeachingAssignment, slot.teaching_assignment_id)
            teacher = store.get(TeacherProfile, assignment.teacher_id)
            day = slot.start_date + timedelta(
                days=(slot.weekday - slot.start_date.weekday()) % 7
            )
            while day < slot.end_exclusive:
                occurrence = AttendanceSession(
                    timetable_slot_id=slot.id,
                    grading_policy_id=ctx.policy,
                    local_date=day,
                    scheduled_end_at=datetime.combine(
                        day, slot.end_time, tzinfo=attendance.ZONE
                    ),
                )
                store.add(occurrence)
                store.flush()
                for placement in store.scalars(
                    select(Enrollment).where(
                        Enrollment.class_section_id == assignment.class_section_id,
                        Enrollment.start_date <= day,
                        Enrollment.end_exclusive > day,
                    )
                ).all():
                    store.add(
                        AttendanceRecord(
                            attendance_session_id=occurrence.id,
                            enrollment_id=placement.id,
                            status="present",
                        )
                    )
                store.flush()
                occurrence.status = "submitted"
                occurrence.submitted_by = teacher.user_id
                occurrence.submitted_at = actual
                store.flush()
                day += timedelta(days=7)
    return ctx


def stage(ctx):
    path = f"{ADMIN}/terms/{ctx.ids.term}/publication"
    response = ctx.admin_client.get(path, headers=HTML)
    assert response.status_code == 200, response.text
    digest = re.search(
        r'name="source_digest"[^>]*value="([^"]+)"', response.text
    ).group(1)
    with ctx.env.app.app_context(), Session(db.engine) as store:
        ids = store.scalars(select(StudentProfile.id).order_by(StudentProfile.id)).all()
    values = {
        "source_digest": digest,
        "reason": "Synthetic complete term reviewed for demonstration.",
    }
    for index, key in enumerate(ids):
        values[f"remarks-{index}-student_id"] = key
        values[f"remarks-{index}-remark"] = "ខិតខំរៀនសូត្រ / Continue your careful work."
    response = post(ctx.admin_client, path, values)
    assert response.status_code == 303, response.text
    return response.location


def publish(ctx):
    path = stage(ctx)
    prove(ctx.proof, path)
    response = post(ctx.admin_client, path, {"confirmed": "y"})
    assert response.status_code == 303, response.text
    with ctx.env.app.app_context(), Session(db.engine) as store:
        return store.scalars(select(TermResult).order_by(TermResult.id)).all()


def test_publish_and_generate_snapshot_pdf(ctx):
    rows = publish(ctx)
    assert len(rows) == 2
    assert rows[0].average == Decimal("80.00")
    response = ctx.admin_client.get(f"{ADMIN}/reports/{rows[0].id}.pdf", headers=HTML)
    assert response.status_code == 200, response.text[:500]
    assert response.data.startswith(b"%PDF-")
    assert "no-store" in response.headers["Cache-Control"]
    assert ctx.admin_client.get(ADMIN + "/reports", headers=HTML).status_code == 200
    with ctx.env.app.app_context(), Session(db.engine) as store:
        term = store.get(Term, ctx.ids.term)
        assert term.status == "locked" and term.current_publication_id
        assert (
            store.get(ResultPublication, term.current_publication_id).status
            == "published"
        )


def count_audits(ctx, action):
    from sqlalchemy import func

    from app.models import AuditLog

    with ctx.env.app.app_context(), Session(db.engine) as store:
        return store.scalar(
            select(func.count()).select_from(AuditLog).where(AuditLog.action == action)
        )


@pytest.mark.parametrize(
    "change",
    ["missing_attendance", "draft_attendance", "unapproved_book", "future_term"],
)
def test_incomplete_term_cannot_be_prepared(ctx, monkeypatch, change):
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        if change == "missing_attendance":
            # A new historical scheduled occurrence without marks is a blocker.
            old = store.scalar(select(TimetableSlot).limit(1))
            other = TimetableSlot(
                teaching_assignment_id=old.teaching_assignment_id,
                classroom_id=old.classroom_id,
                weekday=(old.weekday + 1) % 7,
                start_time=old.start_time,
                end_time=old.end_time,
                start_date=old.start_date,
                end_exclusive=old.end_exclusive,
            )
            store.add(other)
        elif change == "draft_attendance":
            old = store.scalar(select(TimetableSlot).limit(1))
            other = TimetableSlot(
                teaching_assignment_id=old.teaching_assignment_id,
                classroom_id=old.classroom_id,
                weekday=(old.weekday + 2) % 7,
                start_time=old.start_time,
                end_time=old.end_time,
                start_date=old.start_date,
                end_exclusive=old.end_exclusive,
            )
            store.add(other)
            store.flush()
            day = other.start_date + timedelta(
                days=(other.weekday - other.start_date.weekday()) % 7
            )
            store.add(
                AttendanceSession(
                    timetable_slot_id=other.id,
                    grading_policy_id=ctx.policy,
                    local_date=day,
                    scheduled_end_at=datetime.combine(
                        day, other.end_time, tzinfo=attendance.ZONE
                    ),
                )
            )
        elif change == "unapproved_book":
            section = store.get(ClassSection, ctx.ids.section)
            extra = ClassSection(
                term_id=section.term_id,
                curriculum_id=section.curriculum_id,
                code="EMPTY-REVIEW",
                name_kh="ថ្នាក់គំរូ",
                max_students=10,
            )
            store.add(extra)
            store.flush()
            assignment = store.scalar(select(TeachingAssignment))
            copy = TeachingAssignment(
                teacher_id=assignment.teacher_id,
                class_section_id=extra.id,
                curriculum_subject_id=assignment.curriculum_subject_id,
                start_date=assignment.start_date,
                end_exclusive=assignment.end_exclusive,
            )
            store.add(copy)
            store.flush()
            store.add(
                Gradebook(teaching_assignment_id=copy.id, grading_policy_id=ctx.policy)
            )
        else:
            monkeypatch.setattr("app.services.academic_service.today", lambda: ctx.day)
    response = ctx.admin_client.get(
        f"{ADMIN}/terms/{ctx.ids.term}/publication", headers=HTML
    )
    assert response.status_code == 409
    assert count_audits(ctx, "RESULTS_PUBLISHED") == 0


def test_staged_reports_are_never_downloadable(ctx):
    stage(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store:
        key = store.scalar(select(TermResult.id))
    assert (
        ctx.admin_client.get(f"{ADMIN}/reports/{key}.pdf", headers=HTML).status_code
        == 403
    )
    assert "ATT-S1" not in ctx.admin_client.get(ADMIN + "/reports", headers=HTML).text


@pytest.mark.parametrize("change", ["name", "school_heading", "attendance", "expiry"])
def test_stale_or_expired_review_cannot_publish(ctx, change):
    from app.models import SchoolSetting

    path = stage(ctx)
    prove(ctx.proof, path)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        if change == "name":
            store.get(
                StudentProfile, ctx.ids.student
            ).full_name_en = "Changed since review"
        elif change == "school_heading":
            store.add(
                SchoolSetting(
                    key="school_name_en",
                    value="New demonstration school",
                    updated_by=ctx.admin.id,
                )
            )
        elif change == "attendance":
            occurrence = store.scalar(select(AttendanceSession))
            occurrence.status = "locked"
        else:
            ctx.env.now[0] += timedelta(minutes=16)
    token = csrf(ctx.admin_client, "/change-password")
    response = ctx.admin_client.post(
        path, data={"confirmed": "y", "csrf_token": token}, headers=HTML
    )
    assert response.status_code in ({302, 403, 409} if change == "expiry" else {409})
    assert count_audits(ctx, "RESULTS_PUBLISHED") == 0


def test_publish_audit_failure_rolls_back_pointer_and_snapshots_state(ctx, monkeypatch):
    from app.services import publication_service

    path = stage(ctx)
    prove(ctx.proof, path)
    original = publication_service.log_audit

    def fail(*args, **kwargs):
        if args[1] == "RESULTS_PUBLISHED":
            raise RuntimeError("injected publication audit failure")
        return original(*args, **kwargs)

    monkeypatch.setattr(publication_service, "log_audit", fail)
    with pytest.raises(RuntimeError, match="injected"):
        post(ctx.admin_client, path, {"confirmed": "y"})
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.get(Term, ctx.ids.term).current_publication_id is None
        assert store.get(Term, ctx.ids.term).status == "open"
        assert store.scalar(select(ResultPublication.status)) == "staged"
    assert count_audits(ctx, "RESULTS_PUBLISHED") == 0


def test_concurrent_confirmation_is_idempotent(ctx):
    from concurrent.futures import ThreadPoolExecutor

    path = stage(ctx)
    token = prove(ctx.proof, path)
    cookie = ctx.admin_client.get_cookie("session").value

    def execute(_):
        client = ctx.env.app.test_client()
        client.set_cookie("session", cookie)
        return client.post(
            path, data={"csrf_token": token, "confirmed": "y"}, headers=HTML
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(execute, range(2)))
    assert statuses == [303, 303]
    assert count_audits(ctx, "RESULTS_PUBLISHED") == 1


def test_runtime_snapshot_immutability_and_populated_downgrade(ctx, monkeypatch):
    from flask_migrate import downgrade
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    rows = publish(ctx)
    with ctx.env.app.app_context():
        for statement in (
            "UPDATE term_results SET average=0",
            "DELETE FROM term_results",
            "TRUNCATE term_results CASCADE",
            "UPDATE term_result_subjects SET average=0",
            "UPDATE result_publications SET reason='rewritten reason'",
            "UPDATE terms SET current_publication_id=NULL",
        ):
            with Session(db.engine) as store, pytest.raises(DBAPIError):
                store.execute(text(statement))
                store.commit()
        monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", ctx.env.model_db[2])
        with pytest.raises(Exception, match="publication history"):
            downgrade(revision="0009")
        assert db.session.get(TermResult, rows[0].id).average == Decimal("80.00")


def test_unrelated_creator_and_role_and_csrf_denied(ctx):
    from tests.test_authentication import account, enrolled

    path = stage(ctx)
    _, foreign, _ = enrolled(ctx.env, "academic_admin")
    assert foreign.get(path, headers=HTML).status_code == 403
    for role in ("super_admin", "teacher", "student", "parent"):
        if role == "super_admin":
            _, client, _ = enrolled(ctx.env, role)
        else:
            client, _ = sign_in(ctx.env, account(ctx.env, role))
        assert client.get(ADMIN + "/publications", headers=HTML).status_code == 403
        assert client.get(path, headers=HTML).status_code == 403
    prove(ctx.proof, path)
    assert (
        ctx.admin_client.post(path, data={"confirmed": "y"}, headers=HTML).status_code
        == 400
    )
    assert post(ctx.admin_client, path, {}).status_code == 422
    assert count_audits(ctx, "RESULTS_PUBLISHED") == 0


def test_staging_audit_failure_rolls_back_every_snapshot(ctx, monkeypatch):
    from sqlalchemy import func

    from app.models import TermResultSubject
    from app.services import publication_service

    original = publication_service.log_audit

    def fail(*args, **kwargs):
        if args[1] == "CREATE":
            raise RuntimeError("injected staged snapshot audit failure")
        return original(*args, **kwargs)

    monkeypatch.setattr(publication_service, "log_audit", fail)
    with pytest.raises(RuntimeError, match="injected"):
        stage(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store:
        for model in (ResultPublication, TermResult, TermResultSubject):
            assert store.scalar(select(func.count()).select_from(model)) == 0


def test_other_cohort_incomplete_blocks_whole_term(ctx):
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        section = store.get(ClassSection, ctx.ids.other_section)
        student = StudentProfile(student_code="PDF-INCOMPLETE", full_name_kh="សិស្សគំរូ")
        store.add(student)
        store.flush()
        term = store.get(Term, ctx.ids.term)
        store.add(
            Enrollment(
                student_id=student.id,
                class_section_id=section.id,
                start_date=term.end_exclusive - timedelta(days=1),
                end_exclusive=term.end_exclusive,
                reason="Synthetic late placement",
                created_by=ctx.admin.id,
            )
        )
    response = ctx.admin_client.get(
        f"{ADMIN}/terms/{ctx.ids.term}/publication", headers=HTML
    )
    assert response.status_code == 409
    assert count_audits(ctx, "RESULTS_PUBLISHED") == 0
