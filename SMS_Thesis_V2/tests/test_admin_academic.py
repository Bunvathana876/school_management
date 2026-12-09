"""Stage 5A HTTP authorization, real PostgreSQL races and historical integrity."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pyotp
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import (
    AcademicYear,
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    ClassSection,
    Curriculum,
    Enrollment,
    GuardianLink,
    GuardianProfile,
    StudentProfile,
    StudentScore,
    Subject,
    TeacherProfile,
    Term,
    User,
)
from app.services import academic_service as service
from tests.test_authentication import HTML, account, csrf, enrolled, post, sign_in

pytest_plugins = ["tests.test_authentication"]
ROOT = "/admin/academic"


@pytest.fixture
def academic_env(academic_fixture, auth_app):
    user, client, secret = enrolled(auth_app, "academic_admin")
    return SimpleNamespace(
        f=academic_fixture, env=auth_app, user=user, client=client, secret=secret
    )


def values(ctx, resource, row_id):
    with ctx.env.app.app_context(), Session(db.engine) as store:
        model, _, fields, _ = service.RESOURCES[resource]
        row = store.get(model, row_id)
        result = {k: getattr(row, k) for k in fields}
        result.update(expected_version=row.version, reason="approved_correction")
        if "end_exclusive" in result:
            result["last_date"] = (
                result.pop("end_exclusive") - timedelta(days=1)
            ).isoformat()
        for key, val in list(result.items()):
            if type(val) is date:
                result[key] = val.isoformat()
            elif key == "is_active":
                result[key] = "true" if val else "false"
            elif key == "is_current":
                result[key] = "y" if val else ""
            elif val is None:
                result[key] = "0" if key == "homeroom_teacher_id" else ""
        return result


def edit(ctx, resource, row_id, **changes):
    data = values(ctx, resource, row_id)
    data.update(changes)
    return post(ctx.client, f"{ROOT}/{resource}/{row_id}/edit", data)


def destination(ctx, code="DEST", capacity=2, curriculum_id=None):
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        row = ClassSection(
            code=code,
            name_kh="ថ្នាក់សាកល្បង",
            name_en="Synthetic class",
            term_id=ctx.f.term.id,
            curriculum_id=curriculum_id or ctx.f.curriculum.id,
            default_room_id=ctx.f.room.id,
            max_students=capacity,
        )
        store.add(row)
        store.flush()
        return row.id


def prepare_guardian(ctx):
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        parent = GuardianProfile(
            guardian_code="PAR-PROFILE", full_name_kh="អាណាព្យាបាលសាកល្បង"
        )
        store.add(parent)
        store.flush()
        parent_id = parent.id
    response = post(
        ctx.client,
        ROOT + "/parent-links/new",
        {
            "guardian_id": parent_id,
            "student_id": ctx.f.student.id,
            "relationship_kh": "ម្តាយ",
            "relationship_en": "Mother",
            "verification_reference": "SYNTHETIC-VERIFY-001",
            "verified": "y",
        },
    )
    assert response.status_code == 303
    return response.location


def prove(ctx, path):
    response = ctx.client.get(path, headers=HTML)
    assert response.status_code == 302 and response.location == "/step-up"
    ctx.env.now[0] += timedelta(seconds=31)
    response = post(
        ctx.client,
        "/step-up",
        {
            "password": ctx.user.password,
            "code": pyotp.TOTP(ctx.secret).at(ctx.env.now[0]),
        },
    )
    assert response.status_code == 303 and response.location == path
    return csrf(ctx.client, path)


def test_setup_flow_current_year_course_calendar_and_bilingual_class(academic_env):
    ctx = academic_env
    response = post(
        ctx.client,
        ROOT + "/years/new",
        {
            "code": "Y2027",
            "name": "Synthetic 2027",
            "start_date": "2027-01-01",
            "last_date": "2027-12-31",
            "is_current": "y",
            "status": "setup",
            "reason": "initial_setup",
        },
    )
    assert response.status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        year = store.scalar(select(AcademicYear).where(AcademicYear.code == "Y2027"))
        year_id = year.id
        assert year.end_exclusive == date(2028, 1, 1)
        assert store.query(AcademicYear).filter_by(is_current=True).count() == 1
    for code, program in [("K12", "k12_khmer"), ("ENG-EVE", "short_course")]:
        assert (
            post(
                ctx.client,
                ROOT + "/terms/new",
                {
                    "academic_year_id": year_id,
                    "code": code,
                    "name": "Synthetic calendar",
                    "program_type": program,
                    "start_date": "2027-01-01",
                    "last_date": "2027-06-30",
                    "status": "setup",
                    "reason": "initial_setup",
                },
            ).status_code
            == 303
        )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        term_id = store.scalar(select(Term.id).where(Term.code == "K12"))
        course_id = store.scalar(select(Term.id).where(Term.code == "ENG-EVE"))
    data = {
        "code": "G1-A",
        "name_kh": "ថ្នាក់ទី១ ក",
        "name_en": "Grade 1A",
        "term_id": term_id,
        "curriculum_id": ctx.f.curriculum.id,
        "homeroom_teacher_id": ctx.f.teacher.id,
        "default_room_id": ctx.f.room.id,
        "max_students": 2,
        "status": "active",
        "reason": "initial_setup",
    }
    assert post(ctx.client, ROOT + "/classes/new", data).status_code == 303
    assert "ថ្នាក់ទី១ ក" in ctx.client.get(ROOT + "/classes?q=G1-A").text
    data.update(code="ENG-CLASS", term_id=course_id)
    assert (
        post(ctx.client, ROOT + "/classes/new", data).status_code == 422
    )  # excluded from K12 selector
    assert ctx.client.get(ROOT + "/subjects").status_code == 200


@pytest.mark.parametrize(
    "resource,changes,status",
    [
        ("years", {"last_date": "2026-12-30"}, 409),
        ("terms", {"name": "Changed while locked"}, 409),
        ("classrooms", {"capacity": 1}, 409),
        ("classes", {"max_students": 1}, 409),
        ("classes", {"max_students": 3}, 409),
        ("classes", {"status": "archived"}, 409),
        ("grades", {"is_active": "false"}, 409),
        ("subjects", {"is_active": "false"}, 409),
        ("curricula", {"is_active": "false"}, 409),
    ],
)
def test_referenced_and_locked_setup_changes_rejected(
    academic_env, resource, changes, status
):
    ctx = academic_env
    ids = {
        "years": ctx.f.term.academic_year_id,
        "terms": ctx.f.term.id,
        "classrooms": ctx.f.room.id,
        "classes": ctx.f.section.id,
        "grades": ctx.f.curriculum.grade_level_id,
        "subjects": ctx.f.subject.id,
        "curricula": ctx.f.curriculum.id,
    }
    if resource == "terms":
        with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
            store.get(Term, ctx.f.term.id).status = "locked"
        changes["status"] = "open"
    assert edit(ctx, resource, ids[resource], **changes).status_code == status


def test_soft_archive_restore_stale_and_invalid_inputs(academic_env):
    ctx = academic_env
    assert (
        post(
            ctx.client,
            ROOT + "/subjects/new",
            {
                "code": "NEW",
                "name_kh": "សាកល្បង",
                "name_en": "Synthetic",
                "is_active": "true",
                "reason": "initial_setup",
            },
        ).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        row_id = store.scalar(select(Subject.id).where(Subject.code == "NEW"))
    stale = values(ctx, "subjects", row_id)
    assert (
        edit(ctx, "subjects", row_id, is_active="false", reason="archive").status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.get(Subject, row_id).deleted_at is not None
    assert post(ctx.client, f"{ROOT}/subjects/{row_id}/edit", stale).status_code == 409
    assert (
        edit(ctx, "subjects", row_id, is_active="true", reason="restore").status_code
        == 303
    )
    assert edit(ctx, "subjects", row_id, name_kh="   ").status_code == 422
    assert edit(ctx, "subjects", row_id, code="CHANGED").status_code == 409
    assert ctx.client.post(f"{ROOT}/subjects/{row_id}/edit", data={}).status_code == 400
    for query in ("page=0", "page=no", "q=" + "x" * 101):
        assert ctx.client.get(ROOT + "/subjects?" + query).status_code == 400
    assert (
        post(
            ctx.client,
            ROOT + "/years/new",
            {
                "code": "BAD",
                "name": "Bad",
                "start_date": "2028-01-01",
                "last_date": "9999-12-31",
                "status": "setup",
                "reason": "initial_setup",
            },
        ).status_code
        == 400
    )


def test_minimal_profile_registration_compatible_account_and_no_pii_audit(academic_env):
    ctx = academic_env
    student_account = account(ctx.env, "student")
    data = {
        "profile_code": "NEW-STUDENT",
        "full_name_kh": "សិស្សថ្មី",
        "full_name_en": "<script>unsafe</script>",
        "user_id": student_account.id,
    }
    assert post(ctx.client, ROOT + "/profiles/students/new", data).status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        student = store.scalar(
            select(StudentProfile).where(StudentProfile.student_code == "NEW-STUDENT")
        )
        assert student.user_id == student_account.id
        event = store.scalar(
            select(AuditLog).where(
                AuditLog.target_type == "student_profiles", AuditLog.action == "CREATE"
            )
        )
        assert "full_name_kh" not in event.after_data and "សិស្សថ្មី" not in str(
            event.after_data
        )
    data["profile_code"] = "OTHER"
    data["user_id"] = ctx.user.id
    assert post(ctx.client, ROOT + "/profiles/students/new", data).status_code == 422
    data["user_id"] = 0
    assert post(ctx.client, ROOT + "/profiles/students/new", data).status_code == 303


def test_curriculum_new_version_and_offering_preserve_referenced_version(academic_env):
    ctx = academic_env
    assert (
        post(
            ctx.client,
            f"{ROOT}/curricula/{ctx.f.curriculum.id}/subjects/new",
            {
                "expected_version": ctx.f.curriculum.version,
                "subject_id": ctx.f.subject.id,
                "is_required": "y",
            },
        ).status_code
        == 409
    )
    assert (
        post(
            ctx.client,
            ROOT + "/curricula/new",
            {
                "grade_level_id": ctx.f.curriculum.grade_level_id,
                "stream": ctx.f.curriculum.stream,
                "curriculum_version": 2,
                "effective_date": "2026-01-01",
                "is_active": "true",
                "reason": "initial_setup",
            },
        ).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        row = store.scalar(select(Curriculum).where(Curriculum.curriculum_version == 2))
        row_id, version = row.id, row.version
    assert (
        post(
            ctx.client,
            f"{ROOT}/curricula/{row_id}/subjects/new",
            {
                "expected_version": version,
                "subject_id": ctx.f.subject.id,
                "is_required": "y",
            },
        ).status_code
        == 303
    )


def test_homeroom_requires_active_teacher_profile_and_compatible_account(academic_env):
    ctx = academic_env
    teacher_account = account(ctx.env, "teacher")
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        teacher = store.get(TeacherProfile, ctx.f.teacher.id)
        teacher.user_id = teacher_account.id
        store.get(User, teacher_account.id).is_active = False
    assert (
        edit(
            ctx, "classes", ctx.f.section.id, homeroom_teacher_id=ctx.f.teacher.id
        ).status_code
        == 409
    )


def test_enrollment_dates_capacity_and_concurrent_last_seat(academic_env):
    ctx = academic_env
    path = f"{ROOT}/classes/{ctx.f.section.id}/enroll"
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        third = StudentProfile(student_code="THIRD", full_name_kh="សាកល្បង")
        store.add(third)
        store.flush()
        third_id = third.id
    nonce = csrf(ctx.client, path)
    cookie = ctx.client.get_cookie("session").value

    def worker(student_id):
        client = ctx.env.app.test_client()
        client.set_cookie("session", cookie)
        return client.post(
            path,
            data={
                "csrf_token": nonce,
                "student_id": student_id,
                "start_date": "2026-01-01",
                "last_date": "2026-06-30",
            },
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        result = list(pool.map(worker, [ctx.f.other_student.id, third_id]))
    assert sorted(result) == [303, 409]
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(Enrollment).count() == 2
    assert (
        post(
            ctx.client,
            path,
            {
                "student_id": ctx.f.student.id,
                "start_date": "2025-12-31",
                "last_date": "2026-06-30",
            },
        ).status_code
        == 409
    )


def test_transfer_atomic_history_and_adjacent_interval(academic_env):
    ctx = academic_env
    target = destination(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        score = StudentScore(
            gradebook_id=ctx.f.gradebook.id,
            assessment_id=ctx.f.assessment.id,
            student_id=ctx.f.student.id,
            enrollment_id=ctx.f.enrollment.id,
            status="recorded",
            score=Decimal(30),
            recorded_by=ctx.user.id,
        )
        store.add(score)
        held = AttendanceSession(
            timetable_slot_id=ctx.f.slot.id,
            local_date=date(2026, 1, 5),
            scheduled_end_at=datetime(2026, 1, 5, 2, tzinfo=timezone.utc),
        )
        store.add(held)
        store.flush()
        store.add(
            AttendanceRecord(
                attendance_session_id=held.id,
                enrollment_id=ctx.f.enrollment.id,
                status="present",
            )
        )
    response = post(
        ctx.client,
        f"{ROOT}/enrollments/{ctx.f.enrollment.id}/transfer",
        {
            "expected_version": ctx.f.enrollment.version,
            "destination_id": target,
            "effective_date": "2026-03-01",
            "confirmed": "y",
        },
    )
    assert response.status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        old = store.get(Enrollment, ctx.f.enrollment.id)
        assert old.status == "transferred" and old.end_exclusive == date(2026, 3, 1)
        new = store.scalar(select(Enrollment).where(Enrollment.id != old.id))
        assert new.start_date == old.end_exclusive and new.end_exclusive == date(
            2026, 7, 1
        )
        assert store.query(StudentScore).one().enrollment_id == old.id
        assert store.query(AttendanceRecord).one().enrollment_id == old.id
    assert "transferred" in ctx.client.get(f"{ROOT}/classes/{ctx.f.section.id}").text


def test_transfer_rejects_historical_eligibility_conflict_and_full_destination(
    academic_env,
):
    ctx = academic_env
    target = destination(ctx, capacity=1)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.add(
            StudentScore(
                gradebook_id=ctx.f.gradebook.id,
                assessment_id=ctx.f.assessment.id,
                student_id=ctx.f.student.id,
                enrollment_id=ctx.f.enrollment.id,
                status="recorded",
                score=Decimal(30),
                recorded_by=ctx.user.id,
            )
        )
    path = f"{ROOT}/enrollments/{ctx.f.enrollment.id}/transfer"
    assert (
        post(
            ctx.client,
            path,
            {
                "expected_version": ctx.f.enrollment.version,
                "destination_id": target,
                "effective_date": "2026-01-02",
                "confirmed": "y",
            },
        ).status_code
        == 409
    )
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.add(
            Enrollment(
                student_id=ctx.f.other_student.id,
                class_section_id=target,
                start_date=date(2026, 1, 1),
                end_exclusive=date(2026, 7, 1),
                reason="Synthetic occupant",
                created_by=ctx.user.id,
            )
        )
    assert (
        post(
            ctx.client,
            path,
            {
                "expected_version": ctx.f.enrollment.version,
                "destination_id": target,
                "effective_date": "2026-03-01",
                "confirmed": "y",
            },
        ).status_code
        == 409
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.get(Enrollment, ctx.f.enrollment.id).end_exclusive == date(
            2026, 7, 1
        )
        assert store.query(Enrollment).count() == 2


def test_guardian_grant_revoke_requires_exact_fresh_confirmation(academic_env):
    ctx = academic_env
    path = prepare_guardian(ctx)
    assert (
        ctx.client.post(
            path,
            data={
                "csrf_token": csrf(ctx.client, ROOT + "/parent-links/new"),
                "confirmed": "y",
            },
        ).status_code
        == 403
    )
    nonce = prove(ctx, path)
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(GuardianLink).one().status == "pending"
    assert (
        ctx.client.post(path, data={"csrf_token": nonce, "confirmed": "y"}).status_code
        == 303
    )
    assert (
        ctx.client.post(path, data={"csrf_token": nonce, "confirmed": "y"}).status_code
        == 403
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        link = store.query(GuardianLink).one()
        link_id = link.id
        assert link.status == "active" and link.verified_by == ctx.user.id
        revoke = f"{ROOT}/parent-links/{link.id}/{link.version}/revoke"
    nonce = prove(ctx, revoke)
    assert (
        ctx.client.post(
            revoke, data={"csrf_token": nonce, "confirmed": "y"}
        ).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        link = store.get(GuardianLink, link_id)
        assert link.status == "revoked" and link.revoked_at
    assert ctx.client.get(path).status_code == 403


@pytest.mark.parametrize("role", ["super_admin", "teacher", "student", "parent"])
def test_every_academic_route_denies_other_roles(academic_env, role):
    ctx = academic_env
    if role == "super_admin":
        _, client, _ = enrolled(ctx.env, role)
    else:
        user = account(ctx.env, role)
        client, _ = sign_in(ctx.env, user)
    nonce = csrf(client)
    paths = [
        "/dashboard",
        "/years",
        "/years/new",
        f"/terms/{ctx.f.term.id}/edit",
        "/grades",
        "/curricula",
        "/subjects",
        "/classrooms",
        "/classes",
        f"/classes/{ctx.f.section.id}",
        f"/classes/{ctx.f.section.id}/enroll",
        f"/enrollments/{ctx.f.enrollment.id}/transfer",
        "/parent-links",
        "/parent-links/new",
        "/parent-links/1/1/verify",
        "/profiles/students/new",
    ]
    for path in paths:
        assert client.get(ROOT + path).status_code == 403, (role, path)
        response = client.post(ROOT + path, data={"csrf_token": nonce})
        assert response.status_code in {403, 405}, (role, path, response.status_code)


@pytest.mark.parametrize("operation", ["setup", "enroll", "transfer", "link"])
def test_domain_audit_failure_rolls_back_academic_operations(academic_env, operation):
    ctx = academic_env
    target = destination(ctx)
    cluster = ctx.env.model_db[0]
    if operation == "setup":
        path = ROOT + "/subjects/new"
        data = {
            "code": "ROLLBACK",
            "name_kh": "សាកល្បង",
            "name_en": "Rollback",
            "is_active": "true",
            "reason": "initial_setup",
        }
    elif operation == "enroll":
        path = f"{ROOT}/classes/{target}/enroll"
        data = {
            "student_id": ctx.f.other_student.id,
            "start_date": "2026-01-01",
            "last_date": "2026-06-30",
        }
    elif operation == "transfer":
        path = f"{ROOT}/enrollments/{ctx.f.enrollment.id}/transfer"
        data = {
            "expected_version": ctx.f.enrollment.version,
            "destination_id": target,
            "effective_date": "2026-03-01",
            "confirmed": "y",
        }
    else:
        path = prepare_guardian(ctx)
        nonce = prove(ctx, path)
        data = {"confirmed": "y"}
    if operation != "link":
        nonce = csrf(ctx.client, path)
    with cluster.connect() as conn, conn.cursor() as cur:
        cur.execute("REVOKE INSERT ON audit_logs FROM sms_app_user")
    try:
        assert (
            ctx.client.post(path, data=data | {"csrf_token": nonce}).status_code == 503
        )
    finally:
        with cluster.connect() as conn, conn.cursor() as cur:
            cur.execute("GRANT INSERT ON audit_logs TO sms_app_user")
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(Enrollment).count() == 1
        assert store.get(Enrollment, ctx.f.enrollment.id).status == "active"
        assert (
            store.scalar(select(Subject.id).where(Subject.code == "ROLLBACK")) is None
        )
        if operation == "link":
            assert store.query(GuardianLink).one().status == "pending"


def test_guardian_authority_revokes_live_parent_access(academic_env):
    from app.security.policies import can_user_view_student

    ctx = academic_env
    path = prepare_guardian(ctx)
    parent = account(ctx.env, "parent")
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        profile = store.query(GuardianProfile).one()
        profile.user_id = parent.id
    nonce = prove(ctx, path)
    assert (
        ctx.client.post(path, data={"csrf_token": nonce, "confirmed": "y"}).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        actor = store.get(User, parent.id)
        assert can_user_view_student(actor, ctx.f.student.id)
        link = store.query(GuardianLink).one()
        revoke = f"{ROOT}/parent-links/{link.id}/{link.version}/revoke"
    nonce = prove(ctx, revoke)
    assert (
        ctx.client.post(
            revoke, data={"csrf_token": nonce, "confirmed": "y"}
        ).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert not can_user_view_student(store.get(User, parent.id), ctx.f.student.id)


def test_future_ended_segments_still_take_capacity_and_boundary_is_adjacent(
    academic_env,
):
    ctx = academic_env
    target = destination(ctx, capacity=1)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.add(
            Enrollment(
                student_id=ctx.f.other_student.id,
                class_section_id=target,
                start_date=date(2026, 1, 1),
                end_exclusive=date(2026, 3, 1),
                status="transferred",
                reason="Synthetic ended segment",
                created_by=ctx.user.id,
            )
        )
        third = StudentProfile(student_code="BOUNDARY", full_name_kh="សាកល្បង")
        store.add(third)
        store.flush()
        student_id = third.id
    path = f"{ROOT}/classes/{target}/enroll"
    assert (
        post(
            ctx.client,
            path,
            {
                "student_id": student_id,
                "start_date": "2026-02-28",
                "last_date": "2026-03-31",
            },
        ).status_code
        == 409
    )
    assert (
        post(
            ctx.client,
            path,
            {
                "student_id": student_id,
                "start_date": "2026-03-01",
                "last_date": "2026-03-31",
            },
        ).status_code
        == 303
    )


def test_locked_term_denies_classes_enrollment_and_transfer(academic_env):
    ctx = academic_env
    target = destination(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(Term, ctx.f.term.id).status = "locked"
    assert edit(ctx, "classes", ctx.f.section.id, name_en="Changed").status_code == 409
    assert (
        post(
            ctx.client,
            f"{ROOT}/classes/{target}/enroll",
            {
                "student_id": ctx.f.other_student.id,
                "start_date": "2026-01-01",
                "last_date": "2026-06-30",
            },
        ).status_code
        == 409
    )
    assert (
        post(
            ctx.client,
            f"{ROOT}/enrollments/{ctx.f.enrollment.id}/transfer",
            {
                "expected_version": ctx.f.enrollment.version,
                "destination_id": target,
                "effective_date": "2026-03-01",
                "confirmed": "y",
            },
        ).status_code
        == 409
    )
    assert ctx.client.get(ROOT + "/classes/99999999999999999999999").status_code == 403
    assert (
        ctx.client.get(
            ROOT + "/parent-links/99999999999999999999999/1/verify"
        ).status_code
        == 403
    )


def test_calendar_overlap_bounds_and_pagination(academic_env):
    ctx = academic_env
    data = {
        "academic_year_id": ctx.f.term.academic_year_id,
        "code": "OVERLAP",
        "name": "Synthetic overlap",
        "program_type": "k12_khmer",
        "start_date": "2026-02-01",
        "last_date": "2026-03-01",
        "status": "setup",
        "reason": "initial_setup",
    }
    assert post(ctx.client, ROOT + "/terms/new", data).status_code == 409
    data.update(code="OUTSIDE", program_type="short_course", start_date="2025-12-01")
    assert post(ctx.client, ROOT + "/terms/new", data).status_code == 409
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        for i in range(30):
            store.add(Subject(code=f"SUB-{i}", name_kh="សាកល្បង", name_en="Synthetic"))
    first = ctx.client.get(ROOT + "/subjects")
    second = ctx.client.get(ROOT + "/subjects?page=2")
    assert first.status_code == second.status_code == 200
    assert first.text.count("<article") == 25 and second.text.count("<article") == 6
    assert "Next" in first.text and "Previous" in second.text


def test_guardian_stale_version_cross_operation_and_expired_proof(academic_env):
    ctx = academic_env
    path = prepare_guardian(ctx)
    nonce = prove(ctx, path)
    assert (
        ctx.client.post(
            path.replace("/verify", "/revoke"),
            data={"csrf_token": nonce, "confirmed": "y"},
        ).status_code
        == 403
    )
    nonce = prove(ctx, path)
    ctx.env.now[0] += timedelta(seconds=300)
    assert (
        ctx.client.post(path, data={"csrf_token": nonce, "confirmed": "y"}).status_code
        == 403
    )
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.query(GuardianLink).one().relationship_en = "Corrected pending label"
    assert ctx.client.get(path, headers=HTML).status_code == 403


def test_reference_setup_and_pending_mfa_denial(academic_env):
    ctx = academic_env
    assert (
        post(
            ctx.client,
            ROOT + "/grades/new",
            {
                "code": "G13-TEST",
                "name_kh": "សាកល្បង",
                "name_en": "Synthetic",
                "education_level": "upper_secondary",
                "ordinal": 13,
                "is_active": "true",
                "reason": "initial_setup",
            },
        ).status_code
        == 303
    )
    assert (
        post(
            ctx.client,
            ROOT + "/classrooms/new",
            {
                "room_code": "NEW-ROOM",
                "label": "Synthetic room",
                "building": "A",
                "capacity": 30,
                "is_active": "true",
                "reason": "initial_setup",
            },
        ).status_code
        == 303
    )
    user = account(ctx.env, "academic_admin")
    client, _ = sign_in(ctx.env, user)
    assert client.get(ROOT + "/years").status_code == 403
