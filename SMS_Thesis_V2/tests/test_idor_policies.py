"""Live-query ABAC: role, independent profiles, dated scope, state and field limits."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import (
    User,
    StudentProfile,
    TeacherProfile,
    GuardianProfile,
    GuardianLink,
    AttendanceSession,
    StudentScore,
    Term,
)
from app.security.policies import (
    can_user_view_student,
    student_scope,
    can_teacher_manage_slot,
    can_teacher_grade_assessment,
)


@pytest.fixture
def policy_fixture(academic_fixture):
    f = academic_fixture

    def account(code, role):
        return f.add(
            User,
            user_code=code,
            login_normalized=code,
            role=role,
            password_hash="unusable-test-hash",
            must_change_password=False,
        )

    f.teacher_user = account("TCH-LOGIN", "teacher")
    f.teacher.user_id = f.teacher_user.id
    f.student_user = account("STU-LOGIN", "student")
    f.student.user_id = f.student_user.id
    f.parent_user = account("PAR-LOGIN", "parent")
    f.other_teacher_user = account("TCH-OTHER", "teacher")
    f.add(
        TeacherProfile,
        teacher_code="TCH-OTHER",
        full_name_kh="គ្រូសាកល្បង២",
        user_id=f.other_teacher_user.id,
    )
    f.other_parent_user = account("PAR-OTHER", "parent")
    f.guardian = f.add(
        GuardianProfile,
        guardian_code="PAR-PROFILE",
        full_name_kh="អាណាព្យាបាលសាកល្បង",
        user_id=f.parent_user.id,
    )
    f.link = f.add(
        GuardianLink,
        guardian_id=f.guardian.id,
        student_id=f.student.id,
        relationship_kh="អាណាព្យាបាល",
        status="active",
        verified_by=f.admin.id,
        verified_at=datetime.now(timezone.utc),
        verification_reference="synthetic-reference",
    )
    f.super_admin = db.session.scalar(select(User).where(User.role == "super_admin"))
    f.now = datetime(2026, 1, 5, 3, tzinfo=timezone.utc)
    f.occurrence = f.add(
        AttendanceSession,
        timetable_slot_id=f.slot.id,
        local_date=date(2026, 1, 5),
        scheduled_end_at=datetime(2026, 1, 5, 2, tzinfo=timezone.utc),
    )
    db.session.commit()
    return f


@pytest.mark.parametrize(
    "actor,expected",
    [
        ("admin", True),
        ("super_admin", False),
        ("student_user", True),
        ("parent_user", True),
        ("other_parent_user", False),
        ("teacher_user", False),
        ("other_teacher_user", False),
    ],
)
def test_profile_permission_matrix(policy_fixture, actor, expected):
    f = policy_fixture
    assert can_user_view_student(getattr(f, actor), f.student.id) is expected


def test_self_link_does_not_grant_other_student(policy_fixture):
    f = policy_fixture
    for actor in (f.student_user, f.parent_user, f.teacher_user):
        assert not can_user_view_student(actor, f.other_student.id)
    assert not can_user_view_student(f.admin, 2**63)
    assert not can_user_view_student(f.admin, True)
    assert not can_user_view_student(f.admin, "1 OR 1=1")


def test_teacher_roster_minimum_fields_and_dated_scope(policy_fixture):
    f = policy_fixture
    assert can_user_view_student(
        f.teacher_user, f.student.id, resource="roster", business_date=date(2026, 1, 5)
    )
    assert not can_user_view_student(
        f.teacher_user, f.student.id, resource="roster", business_date=date(2026, 7, 1)
    )
    assert not can_user_view_student(
        f.other_teacher_user,
        f.student.id,
        resource="roster",
        business_date=date(2026, 1, 5),
    )
    assert not can_user_view_student(
        f.teacher_user,
        f.student.id,
        resource="roster",
        business_date=date(2026, 1, 5),
        fields=["date_of_birth"],
    )
    assert not can_user_view_student(f.teacher_user, f.student.id, resource="report")
    assert not can_user_view_student(
        f.student_user, f.student.id, resource="published_results"
    )


def test_collections_are_scoped_before_count_or_pagination(policy_fixture):
    f = policy_fixture
    own = list(
        db.session.execute(
            student_scope(f.student_user).order_by(StudentProfile.id).limit(10)
        ).mappings()
    )
    linked = list(db.session.execute(student_scope(f.parent_user)).mappings())
    unrelated = list(db.session.execute(student_scope(f.other_parent_user)).mappings())
    assert [p["id"] for p in own] == [f.student.id]
    assert [p["id"] for p in linked] == [f.student.id]
    assert unrelated == []


def test_revocation_and_profile_disable_seen_without_new_login(policy_fixture):
    f = policy_fixture
    assert can_user_view_student(f.parent_user, f.student.id)
    link_id = f.link.id
    with Session(db.engine) as other, other.begin():
        link = other.get(GuardianLink, link_id)
        link.status = "revoked"
        link.revoked_at = datetime.now(timezone.utc)
    assert not can_user_view_student(f.parent_user, f.student.id)
    user_id = f.student_user.id
    with Session(db.engine) as other, other.begin():
        other.get(User, user_id).is_active = False
    assert not can_user_view_student(f.student_user, f.student.id)


def test_caller_role_attribute_is_not_authority(policy_fixture):
    f = policy_fixture
    forged = SimpleNamespace(
        id=f.other_parent_user.id, role="academic_admin", is_active=True
    )
    assert not can_user_view_student(forged, f.student.id)


def test_teacher_slot_requires_own_live_assignment(policy_fixture):
    f = policy_fixture
    assert can_teacher_manage_slot(f.teacher_user, f.slot.id, action="view", now=f.now)
    assert not can_teacher_manage_slot(
        f.other_teacher_user, f.slot.id, action="view", now=f.now
    )
    assert not can_teacher_manage_slot(
        f.super_admin, f.slot.id, action="view", now=f.now
    )
    assert not can_teacher_manage_slot(
        f.teacher_user, f.slot.id, now=datetime(2026, 7, 1, tzinfo=timezone.utc)
    )


@pytest.mark.parametrize(
    "offset,expected",
    [(timedelta(hours=47, minutes=59), True), (timedelta(hours=48), False)],
)
def test_attendance_edit_window_exact_boundary(policy_fixture, offset, expected):
    f = policy_fixture
    now = f.occurrence.scheduled_end_at + offset
    assert (
        can_teacher_manage_slot(
            f.teacher_user,
            f.slot.id,
            session_date=date(2026, 1, 5),
            action="mark_attendance",
            now=now,
        )
        is expected
    )


def test_attendance_missing_future_wrong_weekday_cancelled_denied(policy_fixture):
    f = policy_fixture
    assert not can_teacher_manage_slot(
        f.teacher_user, f.slot.id, action="mark_attendance", now=f.now
    )
    for day in (date(2026, 1, 6), date(2026, 1, 12)):
        assert not can_teacher_manage_slot(
            f.teacher_user,
            f.slot.id,
            session_date=day,
            action="mark_attendance",
            now=f.now,
        )
    session_id = f.occurrence.id
    with Session(db.engine) as other, other.begin():
        other.get(AttendanceSession, session_id).status = "cancelled"
    assert not can_teacher_manage_slot(
        f.teacher_user,
        f.slot.id,
        session_date=date(2026, 1, 5),
        action="mark_attendance",
        now=f.now,
    )


def grade(f, **changes):
    values = dict(
        gradebook_id=f.gradebook.id,
        student_id=f.student.id,
        enrollment_id=f.enrollment.id,
        action="grade",
    )
    values.update(changes)
    return can_teacher_grade_assessment(f.teacher_user, f.assessment.id, **values)


def test_assessment_view_is_not_blanket_score_permission(policy_fixture):
    f = policy_fixture
    assert can_teacher_grade_assessment(f.teacher_user, f.assessment.id, action="view")
    assert not can_teacher_grade_assessment(
        f.other_teacher_user, f.assessment.id, action="view"
    )
    assert not can_teacher_grade_assessment(
        f.teacher_user, f.assessment.id, action="grade"
    )
    assert grade(f)
    assert not grade(f, student_id=f.other_student.id)
    assert not grade(f, gradebook_id=987654)
    assert not grade(f, enrollment_id=987654)


def test_existing_score_needs_matching_expected_version(policy_fixture):
    f = policy_fixture
    score = f.add(
        StudentScore,
        gradebook_id=f.gradebook.id,
        assessment_id=f.assessment.id,
        student_id=f.student.id,
        enrollment_id=f.enrollment.id,
        status="recorded",
        score=Decimal("25"),
        recorded_by=f.admin.id,
    )
    db.session.commit()
    assert not grade(f)
    assert grade(f, expected_version=score.version)
    version = score.version
    score_id = score.id
    with Session(db.engine) as other, other.begin():
        other.get(StudentScore, score_id).score = Decimal("26")
    assert not grade(f, expected_version=version)


def test_locked_term_rechecked_even_with_cached_orm_objects(policy_fixture):
    f = policy_fixture
    assert grade(f)
    assert can_teacher_manage_slot(
        f.teacher_user,
        f.slot.id,
        session_date=date(2026, 1, 5),
        action="mark_attendance",
        now=f.now,
    )
    term_id = f.term.id
    with Session(db.engine) as other, other.begin():
        other.get(Term, term_id).status = "locked"
    assert not grade(f)
    assert not can_teacher_manage_slot(
        f.teacher_user,
        f.slot.id,
        session_date=date(2026, 1, 5),
        action="mark_attendance",
        now=f.now,
    )


def test_teacher_collection_projects_only_roster_fields(policy_fixture):
    f = policy_fixture
    rows = (
        db.session.execute(
            student_scope(
                f.teacher_user, resource="roster", business_date=date(2026, 1, 5)
            )
        )
        .mappings()
        .all()
    )
    assert len(rows) == 1
    assert set(rows[0]) == {"id", "student_code", "full_name_kh", "full_name_en"}
    assert not can_user_view_student(
        f.admin, f.student.id, resource="published_results"
    )


pytest_plugins = ["tests.test_authentication"]


def stage8_denial_methods(env, actor_id, endpoint):
    from app.models import AuditLog

    with env.app.app_context(), Session(db.engine) as store:
        events = store.scalars(
            select(AuditLog)
            .where(
                AuditLog.actor_user_id == actor_id,
                AuditLog.action == "AUTHORIZATION_DENIED",
            )
            .order_by(AuditLog.id)
        ).all()
        matches = [
            event for event in events if event.source_context["endpoint"] == endpoint
        ]
        for event in matches:
            assert event.before_data is None
            assert event.after_data == {
                "reason_code": "object",
                "endpoint": endpoint,
                "method": event.source_context["method"],
            }
        return [event.source_context["method"] for event in matches]


def test_teacher_cannot_view_or_grade_another_teachers_class(auth_app):
    from tests.test_authentication import HTML, csrf
    from tests.test_grading_workflow import ctx as grading_context
    from tests.test_grading_workflow import state

    ctx = grading_context.__wrapped__(auth_app)
    book, before = state(ctx)
    path = f"/teacher/gradebooks/{book.id}?assessment={ctx.exams[0]}"
    assert ctx.client.get(path, headers=HTML).status_code == 200
    assert ctx.other_client.get(path, headers=HTML).status_code == 403
    response = ctx.other_client.post(
        path,
        data={
            "csrf_token": csrf(ctx.other_client, "/teacher/gradebooks"),
            "intent": "save",
            "expected_version": book.version,
            "marks-0-enrollment_id": ctx.ids.placement,
            "marks-0-status": "recorded",
            "marks-0-score": "19",
        },
        headers=HTML,
    )
    assert response.status_code == 403
    after, scores = state(ctx)
    assert (after.version, len(scores)) == (book.version, len(before))
    assert stage8_denial_methods(
        ctx.env, ctx.other_teacher.id, "teacher.gradebook"
    ) == ["GET", "POST"]


def test_family_unlinked_grades_and_pdf_are_denied_and_audited(auth_app):
    from app.security.decorators import object_required, role_required
    from tests.test_authentication import HTML, sign_in
    from tests.test_publication_revisions import publish
    from tests.test_reports_localization import ctx as report_context
    from tests.test_reports_localization import family

    # Test-only route: verify the profile policy's HTTP denial for an explicit
    # target without adding an ID-addressable profile to the production app.
    @auth_app.app.get("/verification/profile/<int:student_id>")
    @role_required("student")
    @object_required(can_user_view_student)
    def profile_policy_probe(student_id):
        return "", 204

    ctx = report_context.__wrapped__(auth_app)
    first, other = publish(ctx)[:2]
    student, parent, _ = family(ctx)
    parent_client, _ = sign_in(ctx.env, parent)
    other_child = {"student_id": other.student_id}
    assert (
        parent_client.get(
            "/portal/reports", query_string=other_child, headers=HTML
        ).status_code
        == 403
    )
    forbidden_pdf = f"/portal/reports/{other.id}.pdf"
    response = parent_client.get(forbidden_pdf, headers=HTML)
    assert response.status_code == 403 and response.mimetype != "application/pdf"
    assert stage8_denial_methods(ctx.env, parent.id, "portal.reports") == ["GET"]
    assert stage8_denial_methods(ctx.env, parent.id, "portal.download_report") == [
        "GET"
    ]
    # The production overview is self-only; it ignores a caller's profile ID.
    student_client, _ = sign_in(ctx.env, student)
    home = student_client.get(
        "/portal/overview", query_string=other_child, headers=HTML
    )
    assert home.status_code == 200
    assert first.identity_snapshot["student_code"] in home.text
    assert other.identity_snapshot["student_code"] not in home.text
    assert (
        student_client.get(
            f"/verification/profile/{first.student_id}", headers=HTML
        ).status_code
        == 204
    )
    assert (
        student_client.get(
            f"/verification/profile/{other.student_id}", headers=HTML
        ).status_code
        == 403
    )
    assert stage8_denial_methods(ctx.env, student.id, "profile_policy_probe") == ["GET"]
    assert student_client.get(forbidden_pdf, headers=HTML).status_code == 403
    assert stage8_denial_methods(ctx.env, student.id, "portal.download_report") == [
        "GET"
    ]
