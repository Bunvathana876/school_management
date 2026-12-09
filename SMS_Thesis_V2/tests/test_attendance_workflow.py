"""Real PostgreSQL attendance, teacher scope, revisions, rates and races."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pyotp
import pytest
from flask_migrate import downgrade
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import (
    AcademicYear,
    Assessment,
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    Classroom,
    ClassSection,
    CorrectionRequest,
    Curriculum,
    CurriculumSubject,
    Enrollment,
    GradeLevel,
    GradingPolicy,
    PolicySubject,
    StudentProfile,
    Subject,
    TeacherProfile,
    TeachingAssignment,
    Term,
    TimetableSlot,
)
from app.services import attendance_service as service
from tests.test_authentication import HTML, account, csrf, enrolled, post, sign_in

pytest_plugins = ["tests.test_authentication"]
ADMIN = "/admin/academic"


@pytest.fixture
def ctx(auth_app):
    env = auth_app
    teacher = account(env)
    client, _ = sign_in(env, teacher)
    other_teacher = account(env)
    other_client, _ = sign_in(env, other_teacher)
    admin, admin_client, secret = enrolled(env, "academic_admin")
    today = env.now[0].astimezone(service.ZONE).date()
    day = today - timedelta(days=1)
    first, end = today - timedelta(days=30), today + timedelta(days=45)
    with env.app.app_context(), Session(db.engine) as store, store.begin():

        def add(model, **values):
            row = model(**values)
            store.add(row)
            store.flush()
            return row

        year = add(
            AcademicYear,
            code="ATT-YEAR",
            name="Synthetic year",
            start_date=first,
            end_exclusive=end,
            status="open",
        )
        term = add(
            Term,
            academic_year_id=year.id,
            code="ATT-TERM",
            name="Synthetic attendance term",
            start_date=first,
            end_exclusive=end,
            status="open",
        )
        grade = add(
            GradeLevel,
            code="G6",
            name_kh="ថ្នាក់ទី៦",
            name_en="Grade 6",
            education_level="primary",
            ordinal=6,
        )
        curriculum = add(
            Curriculum, grade_level_id=grade.id, stream="general", effective_date=first
        )
        room = add(Classroom, room_code="ATT-R1", label="Synthetic room", capacity=30)
        profile = add(
            TeacherProfile,
            user_id=teacher.id,
            teacher_code="ATT-T1",
            full_name_kh="គ្រូសាកល្បង",
            full_name_en="Synthetic Teacher",
        )
        other_profile = add(
            TeacherProfile,
            user_id=other_teacher.id,
            teacher_code="ATT-T2",
            full_name_kh="គ្រូផ្សេង",
            full_name_en="Other Teacher",
        )
        subject = add(
            Subject, code="ATT-MATH", name_kh="គណិតវិទ្យា", name_en="Mathematics"
        )
        other_subject = add(
            Subject, code="ATT-ENG", name_kh="ភាសាអង់គ្លេស", name_en="English"
        )
        offering = add(
            CurriculumSubject, curriculum_id=curriculum.id, subject_id=subject.id
        )
        other_offering = add(
            CurriculumSubject, curriculum_id=curriculum.id, subject_id=other_subject.id
        )
        section = add(
            ClassSection,
            term_id=term.id,
            curriculum_id=curriculum.id,
            code="ATT-C1",
            name_kh="ថ្នាក់សាកល្បង",
            name_en="Synthetic class",
            default_room_id=room.id,
            max_students=30,
        )
        other_section = add(
            ClassSection,
            term_id=term.id,
            curriculum_id=curriculum.id,
            code="ATT-C2",
            name_kh="ថ្នាក់ផ្សេង",
            default_room_id=room.id,
            max_students=30,
        )
        student = add(
            StudentProfile,
            student_code="ATT-S1",
            full_name_kh="សិស្សសាកល្បង",
            full_name_en="Synthetic Student",
        )
        foreign_student = add(
            StudentProfile,
            student_code="ATT-S2",
            full_name_kh="សិស្សផ្សេង",
            full_name_en="Other Student",
        )
        placement = add(
            Enrollment,
            student_id=student.id,
            class_section_id=section.id,
            start_date=first,
            end_exclusive=end,
            created_by=admin.id,
            reason="Synthetic placement",
        )
        foreign_placement = add(
            Enrollment,
            student_id=foreign_student.id,
            class_section_id=other_section.id,
            start_date=first,
            end_exclusive=end,
            created_by=admin.id,
            reason="Synthetic placement",
        )
        assignment = add(
            TeachingAssignment,
            teacher_id=profile.id,
            class_section_id=section.id,
            curriculum_subject_id=offering.id,
            start_date=first,
            end_exclusive=end,
        )
        other_assignment = add(
            TeachingAssignment,
            teacher_id=other_profile.id,
            class_section_id=other_section.id,
            curriculum_subject_id=offering.id,
            start_date=first,
            end_exclusive=end,
        )
        english_assignment = add(
            TeachingAssignment,
            teacher_id=other_profile.id,
            class_section_id=section.id,
            curriculum_subject_id=other_offering.id,
            start_date=first,
            end_exclusive=end,
        )
        slot = add(
            TimetableSlot,
            teaching_assignment_id=assignment.id,
            classroom_id=room.id,
            weekday=day.weekday(),
            start_time=time(8),
            end_time=time(9),
            start_date=first,
            end_exclusive=end,
        )
        # Separate room avoids a physical collision while testing other-class IDOR.
        other_room = add(Classroom, room_code="ATT-R2", label="Other room", capacity=30)
        foreign_slot = add(
            TimetableSlot,
            teaching_assignment_id=other_assignment.id,
            classroom_id=other_room.id,
            weekday=day.weekday(),
            start_time=time(8),
            end_time=time(9),
            start_date=first,
            end_exclusive=end,
        )
        english_slot = add(
            TimetableSlot,
            teaching_assignment_id=english_assignment.id,
            classroom_id=room.id,
            weekday=day.weekday(),
            start_time=time(10),
            end_time=time(11),
            start_date=first,
            end_exclusive=end,
        )
        expired_day = day - timedelta(days=3)
        expired_slot = add(
            TimetableSlot,
            teaching_assignment_id=assignment.id,
            classroom_id=room.id,
            weekday=expired_day.weekday(),
            start_time=time(8),
            end_time=time(9),
            start_date=first,
            end_exclusive=end,
        )
        policy = add(
            GradingPolicy,
            term_id=term.id,
            policy_version=1,
            is_demo=True,
            thresholds={"A": 90, "F": 0},
            pass_threshold=Decimal(50),
            attendance_warning_threshold=Decimal(80),
            attendance_rules={
                "late_weight": "1",
                "include_excused": True,
                "edit_window_hours": 48,
            },
            missing_score_rule="block_publication",
            rounding_rule="ROUND_HALF_UP_2DP",
            tie_rule="competition",
            cohort_rule="term_end",
        )
        for index, off in enumerate((offering, other_offering)):
            ps = add(
                PolicySubject,
                grading_policy_id=policy.id,
                curriculum_subject_id=off.id,
                coefficient=Decimal(1),
            )
            add(
                Assessment,
                policy_subject_id=ps.id,
                code=f"ATT-A{index}",
                name="Synthetic assessment",
                kind="quiz",
                local_date=day,
                max_score=Decimal(100),
                weight=Decimal(100),
            )
        policy.status, policy.frozen_at, policy.approved_by = (
            "frozen",
            env.now[0],
            admin.id,
        )
        store.flush()
        term.grading_policy_id = policy.id
        ids = SimpleNamespace(
            slot=slot.id,
            foreign_slot=foreign_slot.id,
            english_slot=english_slot.id,
            expired_slot=expired_slot.id,
            term=term.id,
            year=year.id,
            section=section.id,
            other_section=other_section.id,
            subject=subject.id,
            teacher_profile=profile.id,
            student=student.id,
            foreign_student=foreign_student.id,
            placement=placement.id,
            foreign_placement=foreign_placement.id,
            policy=policy.id,
        )
    return SimpleNamespace(
        env=env,
        teacher=teacher,
        client=client,
        other_teacher=other_teacher,
        other_client=other_client,
        admin=admin,
        admin_client=admin_client,
        secret=secret,
        day=day,
        expired_day=expired_day,
        first=first,
        end=end,
        ids=ids,
    )


def path(ctx, *, slot=None, day=None):
    return f"/teacher/attendance/{slot or ctx.ids.slot}?date={day or ctx.day}"


def open_sheet(ctx):
    response = post(ctx.client, path(ctx), {"intent": "open", "held_confirmed": "y"})
    assert response.status_code == 303, response.text


def current(ctx, slot=None, day=None):
    with ctx.env.app.app_context(), Session(db.engine) as store:
        occurrence = store.scalar(
            select(AttendanceSession).where(
                AttendanceSession.timetable_slot_id == (slot or ctx.ids.slot),
                AttendanceSession.local_date == (day or ctx.day),
            )
        )
        records = (
            store.scalars(
                select(AttendanceRecord)
                .where(AttendanceRecord.attendance_session_id == occurrence.id)
                .order_by(AttendanceRecord.enrollment_id)
            ).all()
            if occurrence
            else []
        )
        return occurrence, records


def marks(ctx, *, status="present", intent="submit", remark=""):
    occurrence, records = current(ctx)
    data = {"expected_version": occurrence.version, "intent": intent, "reviewed": "y"}
    for i, r in enumerate(records):
        data.update(
            {
                f"marks-{i}-enrollment_id": r.enrollment_id,
                f"marks-{i}-expected_version": r.version,
                f"marks-{i}-status": status,
                f"marks-{i}-remark": remark,
            }
        )
    return data


def held(
    ctx, *, slot=None, day=None, status="present", state="submitted", enrollment=None
):
    slot = slot or ctx.ids.expired_slot
    day = day or ctx.expired_day
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        row = store.get(TimetableSlot, slot)
        occurrence = AttendanceSession(
            timetable_slot_id=slot,
            grading_policy_id=ctx.ids.policy,
            local_date=day,
            scheduled_end_at=datetime.combine(day, row.end_time, tzinfo=service.ZONE),
        )
        store.add(occurrence)
        store.flush()
        mark = AttendanceRecord(
            attendance_session_id=occurrence.id,
            enrollment_id=enrollment or ctx.ids.placement,
            status=status,
        )
        store.add(mark)
        store.flush()
        occurrence.status, occurrence.submitted_by, occurrence.submitted_at = (
            state,
            ctx.teacher.id,
            ctx.env.now[0],
        )
        store.flush()
        return occurrence.id, mark.id


def prepare(ctx, record_id, status="absent", remark="Corrected school note"):
    url = f"{ADMIN}/attendance/records/{record_id}/correction"
    with ctx.env.app.app_context(), Session(db.engine) as store:
        row = store.get(AttendanceRecord, record_id)
        occurrence = store.get(AttendanceSession, row.attendance_session_id)
        prior = store.scalar(
            select(CorrectionRequest.id)
            .where(
                CorrectionRequest.target_id == record_id,
                CorrectionRequest.status == "applied",
            )
            .order_by(CorrectionRequest.id.desc())
        )
        data = {
            "record_version": row.version,
            "session_version": occurrence.version,
            "previous_correction_id": prior or 0,
            "status": status,
            "remark": remark,
            "reason": "School register checked against teacher confirmation",
        }
    return post(ctx.admin_client, url, data)


def prove(ctx, url):
    assert ctx.admin_client.get(url, headers=HTML).location == "/step-up"
    ctx.env.now[0] += timedelta(seconds=31)
    response = post(
        ctx.admin_client,
        "/step-up",
        {
            "password": ctx.admin.password,
            "code": pyotp.TOTP(ctx.secret).at(ctx.env.now[0]),
        },
    )
    assert response.status_code == 303 and response.location == url


def test_open_requires_confirmation_defaults_unmarked_and_audits(ctx):
    page = ctx.client.get(path(ctx), headers=HTML)
    assert page.status_code == 200 and "Students stay unmarked" in page.text
    assert post(ctx.client, path(ctx), {"intent": "open"}).status_code == 400
    open_sheet(ctx)
    occurrence, records = current(ctx)
    assert (
        occurrence.status == "draft" and occurrence.grading_policy_id == ctx.ids.policy
    )
    assert [r.status for r in records] == ["unmarked"]
    with ctx.env.app.app_context(), Session(db.engine) as store:
        events = store.scalars(
            select(AuditLog).where(
                AuditLog.target_type == "attendance_records",
                AuditLog.action == "CREATE",
            )
        ).all()
        assert len(events) == 1 and events[0].after_data["status"] == "unmarked"
        assert "full_name_kh" not in events[0].after_data


def test_mark_present_preview_draft_submit_and_teacher_edit(ctx):
    open_sheet(ctx)
    data = marks(ctx, status="unmarked", intent="mark_all_present")
    result = post(ctx.client, path(ctx), data)
    assert result.status_code == 200 and "Nothing has been saved yet" in result.text
    assert current(ctx)[1][0].status == "unmarked"
    assert post(ctx.client, path(ctx), marks(ctx, status="unmarked")).status_code == 400
    assert (
        post(
            ctx.client, path(ctx), marks(ctx, status="late", intent="draft")
        ).status_code
        == 303
    )
    assert current(ctx)[0].status == "draft"
    assert post(ctx.client, path(ctx), marks(ctx, status="late")).status_code == 303
    assert current(ctx)[0].status == "submitted"
    assert (
        post(
            ctx.client,
            path(ctx),
            marks(ctx, status="present", remark="Brief school note"),
        ).status_code
        == 303
    )
    assert current(ctx)[1][0].status == "present"
    assert post(ctx.client, path(ctx), marks(ctx, intent="draft")).status_code == 409


@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "foreign",
        "duplicate",
        "bad_mark",
        "long_remark",
        "no_confirmation",
        "stale",
    ],
)
def test_roster_and_form_tampering(ctx, change):
    open_sheet(ctx)
    data = marks(ctx)
    if change == "missing":
        data = {
            "expected_version": data["expected_version"],
            "intent": "submit",
            "reviewed": "y",
        }
    if change == "foreign":
        data["marks-0-enrollment_id"] = ctx.ids.foreign_placement
    if change == "duplicate":
        for key, value in list(data.items()):
            if key.startswith("marks-0-"):
                data[key.replace("marks-0-", "marks-1-")] = value
    if change == "bad_mark":
        data["marks-0-status"] = "anything"
    if change == "long_remark":
        data["marks-0-remark"] = "x" * 501
    if change == "no_confirmation":
        data.pop("reviewed")
    if change == "stale":
        data["expected_version"] = 999
    assert post(ctx.client, path(ctx), data).status_code in {400, 409, 422}
    assert current(ctx)[0].status == "draft" and current(ctx)[1][0].status == "unmarked"


def test_wrong_teacher_slot_student_and_week_scope(ctx):
    assert ctx.other_client.get(path(ctx), headers=HTML).status_code == 403
    assert (
        ctx.client.get(path(ctx, slot=ctx.ids.foreign_slot), headers=HTML).status_code
        == 403
    )
    page = ctx.client.get(f"/teacher/schedule?week={ctx.day}", headers=HTML)
    assert (
        page.status_code == 200
        and "ATT-C1" in page.text
        and "ATT-C2" not in page.text
        and "English" not in page.text
    )
    assert (
        ctx.client.get(
            f"/teacher/attendance/summary/{ctx.ids.foreign_student}/{ctx.ids.term}",
            headers=HTML,
        ).status_code
        == 403
    )


@pytest.mark.parametrize("role", ["student", "parent", "super_admin", "academic_admin"])
def test_non_teacher_roles_denied(ctx, role):
    if role in {"super_admin", "academic_admin"}:
        _, client, _ = enrolled(ctx.env, role)
    else:
        client, _ = sign_in(ctx.env, account(ctx.env, role))
    for url in ("/teacher/dashboard", "/teacher/schedule", path(ctx)):
        assert client.get(url, headers=HTML).status_code == 403


def test_csrf_anonymous_and_boundaries(ctx):
    assert (
        ctx.client.post(
            path(ctx), data={"intent": "open", "held_confirmed": "y"}, headers=HTML
        ).status_code
        == 400
    )
    assert ctx.env.app.test_client().get(path(ctx), headers=HTML).location == "/login"
    assert (
        ctx.client.get(
            path(ctx, day=ctx.day + timedelta(days=1)), headers=HTML
        ).status_code
        == 409
    )
    assert (
        ctx.client.get(
            path(ctx, day=ctx.day + timedelta(days=7)), headers=HTML
        ).status_code
        == 409
    )
    assert (
        ctx.client.get(
            "/teacher/attendance/99999999999999999999999", headers=HTML
        ).status_code
        == 403
    )
    assert (
        ctx.client.get("/teacher/schedule?week=9999-12-31", headers=HTML).status_code
        == 400
    )


@pytest.mark.parametrize("seconds,allowed", [(-1, True), (0, False), (1, False)])
def test_exact_48_hour_boundary(ctx, seconds, allowed):
    open_sheet(ctx)
    occurrence, _ = current(ctx)
    ctx.env.now[0] = occurrence.scheduled_end_at + timedelta(hours=48, seconds=seconds)
    ctx.client, _ = sign_in(ctx.env, ctx.teacher)
    response = post(ctx.client, path(ctx), marks(ctx))
    assert (response.status_code == 303) is allowed
    if not allowed:
        assert response.status_code == 403


@pytest.mark.parametrize("target", ["term", "teacher", "assignment", "cancelled"])
def test_live_state_changes_deny_marking(ctx, target):
    open_sheet(ctx)
    data = marks(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        if target == "term":
            store.get(Term, ctx.ids.term).status = "locked"
        if target == "teacher":
            store.get(TeacherProfile, ctx.ids.teacher_profile).is_active = False
        if target == "assignment":
            slot = store.get(TimetableSlot, ctx.ids.slot)
            store.get(TeachingAssignment, slot.teaching_assignment_id).status = "ended"
        if target == "cancelled":
            occurrence = store.scalar(
                select(AttendanceSession).where(
                    AttendanceSession.timetable_slot_id == ctx.ids.slot
                )
            )
            occurrence.status = "cancelled"
    response = ctx.client.post(
        path(ctx),
        data={**data, "csrf_token": csrf(ctx.client, "/teacher/dashboard")},
        headers=HTML,
    )
    assert response.status_code in {403, 409}


def test_audit_failure_rolls_back_entire_open(ctx, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("Synthetic audit failure")

    monkeypatch.setattr(service, "log_audit", fail)
    with pytest.raises(RuntimeError, match="Synthetic audit"):
        ctx.client.post(
            path(ctx),
            data={
                "intent": "open",
                "held_confirmed": "y",
                "csrf_token": csrf(ctx.client, "/review/1"),
            },
            headers=HTML,
        )
    assert current(ctx) == (None, [])


def test_concurrent_save_and_duplicate_open(ctx):
    token = csrf(ctx.client, path(ctx))
    cookie = ctx.client.get_cookie("session").value

    def send(data):
        c = ctx.env.app.test_client()
        c.set_cookie("session", cookie)
        return c.post(
            path(ctx), data={**data, "csrf_token": token}, headers=HTML
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(
            pool.map(send, [{"intent": "open", "held_confirmed": "y"}] * 2)
        ) == [303, 303]
    data = marks(ctx)
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(send, [data, data])) == [303, 409]
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.scalar(select(func.count()).select_from(AttendanceSession)) == 1


def test_staged_correction_step_up_original_immutable_and_rate(ctx):
    session_id, record_id = held(ctx)
    response = prepare(ctx, record_id)
    assert response.status_code == 303
    url = response.location
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.get(AttendanceRecord, record_id).status == "present"
    prove(ctx, url)
    assert post(ctx.admin_client, url, {"confirmed": "y"}).status_code == 303
    assert post(ctx.admin_client, url, {"confirmed": "y"}).status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.get(AttendanceRecord, record_id).status == "present"
        amendments = store.scalars(select(CorrectionRequest)).all()
        assert len(amendments) == 1 and amendments[0].status == "applied"
        event = store.scalar(
            select(AuditLog).where(
                AuditLog.target_type == "attendance_records",
                AuditLog.target_id == str(record_id),
                AuditLog.action == "UPDATE",
            )
        )
        assert (
            event.before_data["status"] == "present"
            and event.after_data["status"] == "absent"
            and event.reason == "School register checked against teacher confirmation"
        )
        assert "remark" not in event.after_data
    page = ctx.admin_client.get(f"{ADMIN}/attendance/{session_id}", headers=HTML)
    assert "Absent" in page.text and "Amendment #" in page.text
    summary = ctx.admin_client.get(
        f"{ADMIN}/attendance/students/{ctx.ids.student}/{ctx.ids.term}", headers=HTML
    )
    assert (
        summary.status_code == 200
        and "0.00%" in summary.text
        and "Below the configured" in summary.text
    )


def test_correction_missing_reason_cancelled_or_published_denied(ctx):
    _, record_id = held(ctx)
    url = f"{ADMIN}/attendance/records/{record_id}/correction"
    assert (
        post(ctx.admin_client, url, {"status": "absent", "reason": ""}).status_code
        == 422
    )
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(Term, ctx.ids.term).status = "published"
    assert ctx.admin_client.get(url, headers=HTML).status_code == 409


def test_foreign_admin_cannot_review_proposal_and_superadmin_denied(ctx):
    _, record_id = held(ctx)
    response = prepare(ctx, record_id)
    _, other, _ = enrolled(ctx.env, "academic_admin")
    assert other.get(response.location, headers=HTML).status_code == 403
    _, super_client, _ = enrolled(ctx.env, "super_admin")
    assert super_client.get(f"{ADMIN}/attendance", headers=HTML).status_code == 403
    assert ctx.client.get(response.location, headers=HTML).status_code == 403


def test_correction_audit_failure_keeps_prior_effective_mark(ctx, monkeypatch):
    _, record_id = held(ctx)
    response = prepare(ctx, record_id)
    prove(ctx, response.location)
    token = csrf(ctx.admin_client, response.location)
    original = service.log_audit

    def fail(*args, **kwargs):
        if args[1] == "UPDATE":
            raise RuntimeError("Synthetic amendment audit failure")
        return original(*args, **kwargs)

    monkeypatch.setattr(service, "log_audit", fail)
    with pytest.raises(RuntimeError, match="Synthetic amendment"):
        ctx.admin_client.post(
            response.location,
            data={"confirmed": "y", "csrf_token": token},
            headers=HTML,
        )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.scalar(select(CorrectionRequest)).status == "pending"


def test_summary_counts_finalized_only_and_teacher_subject_scope(ctx):
    held(ctx, status="late")
    held(ctx, slot=ctx.ids.english_slot, day=ctx.day, status="absent")
    open_sheet(ctx)
    teacher = ctx.client.get(
        f"/teacher/attendance/summary/{ctx.ids.student}/{ctx.ids.term}", headers=HTML
    )
    admin = ctx.admin_client.get(
        f"{ADMIN}/attendance/students/{ctx.ids.student}/{ctx.ids.term}", headers=HTML
    )
    assert (
        teacher.status_code == 200
        and "100.00%" in teacher.text
        and "English" not in teacher.text
    )
    assert (
        admin.status_code == 200 and "50.00%" in admin.text and "English" in admin.text
    )
    assert "Data is incomplete" in teacher.text and "Drafts: 1" in teacher.text


def test_no_finalized_sessions_shows_na_not_zero(ctx):
    open_sheet(ctx)
    response = ctx.client.get(
        f"/teacher/attendance/summary/{ctx.ids.student}/{ctx.ids.term}", headers=HTML
    )
    assert (
        response.status_code == 200
        and "N/A" in response.text
        and "Below the configured" not in response.text
    )


def test_database_correction_forgery_and_history_guard(ctx):
    _, record_id = held(ctx)
    response = prepare(ctx, record_id)
    prove(ctx, response.location)
    assert (
        post(ctx.admin_client, response.location, {"confirmed": "y"}).status_code == 303
    )
    with (
        ctx.env.app.app_context(),
        Session(db.engine) as store,
        pytest.raises(IntegrityError),
    ):
        store.execute(
            text(
                "UPDATE correction_requests SET proposed_change=jsonb_build_object('status','present','remark',NULL)"
            )
        )
        store.commit()
    with (
        ctx.env.app.app_context(),
        Session(db.engine) as store,
        pytest.raises(IntegrityError),
    ):
        store.execute(
            text("UPDATE attendance_records SET status='excused' WHERE id=:id"),
            {"id": record_id},
        )
        store.commit()


def test_migration_preserves_history_and_refuses_populated_downgrade(ctx, monkeypatch):
    open_sheet(ctx)
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", ctx.env.model_db[2])
    with (
        ctx.env.app.app_context(),
        pytest.raises(Exception, match="attendance policy or correction history"),
    ):
        downgrade(revision="0007")
    assert current(ctx)[1][0].status == "unmarked"


def policy_variant(ctx, *, include_excused=True, late_weight="1"):
    """Create a new reviewed synthetic policy, never mutate the frozen original."""
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        old = store.get(GradingPolicy, ctx.ids.policy)
        row = GradingPolicy(
            term_id=old.term_id,
            policy_version=old.policy_version + 1,
            is_demo=True,
            thresholds=old.thresholds,
            pass_threshold=old.pass_threshold,
            attendance_warning_threshold=old.attendance_warning_threshold,
            attendance_rules={
                "late_weight": late_weight,
                "include_excused": include_excused,
                "edit_window_hours": 48,
            },
            missing_score_rule=old.missing_score_rule,
            rounding_rule=old.rounding_rule,
            tie_rule=old.tie_rule,
            cohort_rule=old.cohort_rule,
        )
        store.add(row)
        store.flush()
        for source in store.scalars(
            select(PolicySubject).where(PolicySubject.grading_policy_id == old.id)
        ).all():
            child = PolicySubject(
                grading_policy_id=row.id,
                curriculum_subject_id=source.curriculum_subject_id,
                coefficient=source.coefficient,
            )
            store.add(child)
            store.flush()
            store.add(
                Assessment(
                    policy_subject_id=child.id,
                    code="REVIEWED",
                    name="Synthetic assessment",
                    kind="quiz",
                    local_date=ctx.day,
                    max_score=Decimal(100),
                    weight=Decimal(100),
                )
            )
        store.flush()
        row.status, row.approved_by, row.frozen_at = (
            "frozen",
            ctx.admin.id,
            ctx.env.now[0],
        )
        store.flush()
        store.get(Term, ctx.ids.term).grading_policy_id = row.id
        ctx.ids.policy = row.id


@pytest.mark.parametrize("configured", [False, True])
def test_missing_or_incompatible_policy_fails_closed(ctx, configured):
    if configured:
        policy_variant(ctx, late_weight="0.5")
    else:
        with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
            store.get(Term, ctx.ids.term).grading_policy_id = None
    page = ctx.client.get(path(ctx), headers=HTML)
    assert (
        page.status_code == 200
        and "frozen" in page.text
        and "Open attendance</button>" not in page.text
    )
    assert (
        post(
            ctx.client, path(ctx), {"intent": "open", "held_confirmed": "y"}
        ).status_code
        == 409
    )
    assert current(ctx) == (None, [])


@pytest.mark.parametrize(
    "include_excused,expected", [(True, "50.00%"), (False, "66.67%")]
)
def test_excused_policy_and_exact_weighted_overall(ctx, include_excused, expected):
    policy_variant(ctx, include_excused=include_excused)
    for weeks, mark in enumerate(("present", "late", "absent", "excused")):
        held(ctx, day=ctx.expired_day - timedelta(weeks=weeks), status=mark)
    page = ctx.admin_client.get(
        f"{ADMIN}/attendance/students/{ctx.ids.student}/{ctx.ids.term}", headers=HTML
    )
    assert page.status_code == 200 and expected in page.text
    assert "Present 1 · Late 1 · Absent 1 · Excused 1" in page.text


def test_transfer_boundary_and_archived_profile_preserve_dated_roster(ctx):
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        old = store.get(Enrollment, ctx.ids.placement)
        old.end_exclusive, old.status = ctx.day, "transferred"
        store.flush()
        store.add(
            Enrollment(
                student_id=ctx.ids.student,
                class_section_id=ctx.ids.other_section,
                start_date=ctx.day,
                end_exclusive=ctx.end,
                created_by=ctx.admin.id,
                reason="Synthetic dated transfer",
            )
        )
        store.get(StudentProfile, ctx.ids.student).is_active = False
    earlier = ctx.client.get(path(ctx, day=ctx.day - timedelta(days=7)), headers=HTML)
    today = ctx.client.get(path(ctx), headers=HTML)
    destination = ctx.other_client.get(
        path(ctx, slot=ctx.ids.foreign_slot), headers=HTML
    )
    assert earlier.status_code == 200 and "ATT-S1" in earlier.text
    assert today.status_code == 200 and "ATT-S1" not in today.text
    assert destination.status_code == 200 and "ATT-S1" in destination.text


def test_changed_draft_roster_refresh_keeps_new_student_unmarked(ctx):
    open_sheet(ctx)
    original = marks(ctx)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        student = StudentProfile(
            student_code="ATT-NEW",
            full_name_kh="សិស្សថ្មី",
            full_name_en="New synthetic student",
        )
        store.add(student)
        store.flush()
        store.add(
            Enrollment(
                student_id=student.id,
                class_section_id=ctx.ids.section,
                start_date=ctx.first,
                end_exclusive=ctx.end,
                created_by=ctx.admin.id,
                reason="Synthetic late roster registration",
            )
        )
    assert post(ctx.client, path(ctx), original).status_code == 409
    assert "Refresh draft roster" in ctx.client.get(path(ctx), headers=HTML).text
    open_sheet(ctx)
    assert len(current(ctx)[1]) == 2 and all(
        r.status == "unmarked" for r in current(ctx)[1]
    )
    assert post(ctx.client, path(ctx), marks(ctx)).status_code == 303


def test_saved_marks_rollback_if_required_audit_fails(ctx, monkeypatch):
    open_sheet(ctx)
    data = marks(ctx)
    token = csrf(ctx.client, path(ctx))
    original = service.log_audit

    def fail(*args, **kwargs):
        if args[1] == "UPDATE":
            raise RuntimeError("Synthetic save audit failure")
        return original(*args, **kwargs)

    monkeypatch.setattr(service, "log_audit", fail)
    with pytest.raises(RuntimeError, match="Synthetic save"):
        ctx.client.post(path(ctx), data={**data, "csrf_token": token}, headers=HTML)
    assert current(ctx)[0].status == "draft" and current(ctx)[1][0].status == "unmarked"


def test_stale_correction_and_linked_second_amendment(ctx):
    _, record_id = held(ctx)
    first = prepare(ctx, record_id)
    stale = prepare(ctx, record_id, status="late")
    prove(ctx, first.location)
    assert post(ctx.admin_client, first.location, {"confirmed": "y"}).status_code == 303
    prove(ctx, stale.location)
    assert post(ctx.admin_client, stale.location, {"confirmed": "y"}).status_code == 409
    second = prepare(ctx, record_id, status="late")
    prove(ctx, second.location)
    assert (
        post(ctx.admin_client, second.location, {"confirmed": "y"}).status_code == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        rows = store.scalars(
            select(CorrectionRequest)
            .where(CorrectionRequest.status == "applied")
            .order_by(CorrectionRequest.id)
        ).all()
        assert len(rows) == 2 and rows[1].previous_correction_id == rows[0].id
        assert rows[1].old_data["status"] == "absent"
        assert store.get(AttendanceRecord, record_id).status == "present"


def test_expired_correction_cannot_be_applied(ctx):
    _, record_id = held(ctx)
    response = prepare(ctx, record_id)
    ctx.env.now[0] += timedelta(minutes=16)
    prove(ctx, response.location)
    assert ctx.admin_client.get(response.location, headers=HTML).status_code == 409
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.scalar(select(CorrectionRequest)).status == "pending"


def test_concurrent_correction_confirmation_is_idempotent(ctx):
    _, record_id = held(ctx)
    response = prepare(ctx, record_id)
    prove(ctx, response.location)
    token = csrf(ctx.admin_client, response.location)
    cookie = ctx.admin_client.get_cookie("session").value

    def send(_):
        client = ctx.env.app.test_client()
        client.set_cookie("session", cookie)
        return client.post(
            response.location,
            data={"confirmed": "y", "csrf_token": token},
            headers=HTML,
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(send, range(2))) == [303, 303]
    with ctx.env.app.app_context(), Session(db.engine) as store:
        count = store.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(
                AuditLog.target_type == "attendance_records",
                AuditLog.target_id == str(record_id),
                AuditLog.action == "UPDATE",
            )
        )
        assert count == 1


def test_policy_reference_cannot_be_changed_after_collection(ctx):
    open_sheet(ctx)
    with (
        ctx.env.app.app_context(),
        Session(db.engine) as store,
        pytest.raises(IntegrityError),
    ):
        store.get(Term, ctx.ids.term).grading_policy_id = None
        store.commit()
    with (
        ctx.env.app.app_context(),
        Session(db.engine) as store,
        pytest.raises(IntegrityError),
    ):
        store.execute(text("UPDATE attendance_sessions SET grading_policy_id=NULL"))
        store.commit()


def test_output_escapes_names_and_remarks(ctx):
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(
            StudentProfile, ctx.ids.student
        ).full_name_en = "<script>alert(1)</script>"
    open_sheet(ctx)
    assert (
        post(
            ctx.client, path(ctx), marks(ctx, remark="<img src=x onerror=alert(1)>")
        ).status_code
        == 303
    )
    page = ctx.client.get(path(ctx), headers=HTML)
    assert "<script>alert" not in page.text and "&lt;script&gt;" in page.text
    assert "<img src=x" not in page.text and "&lt;img" in page.text


def test_legacy_upgrade_does_not_invent_policy_provenance(ctx, monkeypatch):
    from flask_migrate import upgrade

    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", ctx.env.model_db[2])
    with ctx.env.app.app_context():
        downgrade(revision="0007")
        with db.engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO attendance_sessions(timetable_slot_id,local_date,scheduled_end_at) VALUES (:slot,:day,:end)"
                ),
                {
                    "slot": ctx.ids.slot,
                    "day": ctx.day,
                    "end": datetime.combine(ctx.day, time(9), tzinfo=service.ZONE),
                },
            )
        upgrade()
        with Session(db.engine) as store:
            occurrence = store.scalar(select(AttendanceSession))
            assert (
                occurrence.grading_policy_id is None
                and occurrence.local_date == ctx.day
            )
    page = ctx.client.get(path(ctx), headers=HTML)
    assert (
        page.status_code == 200
        and "Legacy records without policy provenance" in page.text
    )
