"""Stage 5C PostgreSQL scheduling, revision, export and authorization evidence."""

import csv
import io
from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta, timezone
from types import SimpleNamespace

import pytest
from flask_migrate import downgrade, upgrade
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import (
    AcademicYear,
    AuditLog,
    Classroom,
    ClassSection,
    CurriculumSubject,
    Subject,
    TeacherProfile,
    TeachingAssignment,
    Term,
    TimetableSlot,
)
from app.services import academic_service
from app.services import schedule_service as service
from app.services.audit_service import _safe_json
from tests.test_authentication import HTML, account, csrf, enrolled, post, sign_in

pytest_plugins = ["tests.test_authentication"]
ROOT = "/admin/academic"


@pytest.fixture
def ctx(academic_fixture, auth_app):
    user, client, secret = enrolled(auth_app, "academic_admin")
    year = auth_app.now[0].year + 1
    first, end = date(year, 1, 1), date(year, 7, 1)
    with auth_app.app.app_context(), Session(db.engine) as store, store.begin():
        y = AcademicYear(
            code=f"SCHED-{year}",
            name="Synthetic schedule year",
            start_date=first,
            end_exclusive=date(year + 1, 1, 1),
        )
        store.add(y)
        store.flush()
        term = Term(
            academic_year_id=y.id,
            code="SCHED-S1",
            name="Synthetic schedule term",
            start_date=first,
            end_exclusive=end,
        )
        store.add(term)
        store.flush()
        teacher = TeacherProfile(
            teacher_code="SCHED-T2",
            full_name_kh="គ្រូ សាកល្បងទី២",
            full_name_en="Synthetic Teacher Two",
        )
        subject = Subject(
            code="SCHED-SUB2", name_kh="ភាសាសាកល្បង", name_en="Synthetic Language"
        )
        room = Classroom(
            room_code="SCHED-R2", label="Synthetic second room", capacity=10
        )
        store.add_all([teacher, subject, room])
        store.flush()
        offering = CurriculumSubject(
            curriculum_id=academic_fixture.curriculum.id, subject_id=subject.id
        )
        store.add(offering)
        store.flush()
        sections = []
        for n in range(2):
            section = ClassSection(
                term_id=term.id,
                curriculum_id=academic_fixture.curriculum.id,
                code=f"SCHED-C{n + 1}",
                name_kh=f"ថ្នាក់ សាកល្បង {n + 1}",
                name_en=f"Synthetic Class {n + 1}",
                default_room_id=room.id,
                max_students=2,
            )
            store.add(section)
            store.flush()
            sections.append(section)
        assignments = []
        # first, same teacher/different section, different teacher/subject/same section,
        # different teacher/different section (room-only conflict).
        for teacher_id, section, off in [
            (academic_fixture.teacher.id, sections[0], academic_fixture.offering),
            (academic_fixture.teacher.id, sections[1], academic_fixture.offering),
            (teacher.id, sections[0], offering),
            (teacher.id, sections[1], offering),
        ]:
            a = TeachingAssignment(
                teacher_id=teacher_id,
                class_section_id=section.id,
                curriculum_subject_id=off.id,
                start_date=first,
                end_exclusive=end,
            )
            store.add(a)
            store.flush()
            assignments.append(a.id)
        ids = SimpleNamespace(
            term=term.id,
            year=y.id,
            section=sections[0].id,
            section2=sections[1].id,
            teacher=academic_fixture.teacher.id,
            teacher2=teacher.id,
            subject=academic_fixture.subject.id,
            subject2=subject.id,
            room=academic_fixture.room.id,
            room2=room.id,
            assignments=assignments,
            curriculum=academic_fixture.curriculum.id,
        )
    return SimpleNamespace(
        f=academic_fixture,
        env=auth_app,
        user=user,
        client=client,
        secret=secret,
        ids=ids,
        first=first,
        end=end,
    )


def values(ctx, **changes):
    return dict(
        assignment_id=ctx.ids.assignments[0],
        classroom_id=ctx.ids.room,
        weekday=0,
        start_time="08:00",
        end_time="09:00",
        first=ctx.first.isoformat(),
        last=(ctx.end - timedelta(days=1)).isoformat(),
        **changes,
    )


def submit(ctx, changes=None, path=None):
    data = values(ctx)
    data.update(changes or {})
    return post(ctx.client, path or ROOT + "/timetable/new", data)


def created_slot(ctx):
    assert submit(ctx).status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        slot = store.scalar(
            select(TimetableSlot).where(
                TimetableSlot.teaching_assignment_id == ctx.ids.assignments[0]
            )
        )
        return slot.id, slot.version


def edit_values(ctx, slot_id, version, **changes):
    data = values(ctx)
    data.update(
        expected_version=version,
        first=date(ctx.first.year, 4, 1).isoformat(),
        start_time="10:00",
        end_time="11:00",
    )
    data.update(changes)
    return post(ctx.client, f"{ROOT}/timetable/{slot_id}/edit", data)


def test_success_weekly_class_teacher_print_csv_and_audit(ctx):
    response = submit(ctx)
    assert response.status_code == 303
    page = ctx.client.get(response.location)
    assert (
        "SCHED-C1" in page.text
        and "គណិតវិទ្យាសាកល្បង" in page.text
        and "08:00" in page.text
    )
    week = (ctx.first + timedelta(days=7)).isoformat()
    for scope, ref in [("class", ctx.ids.section), ("teacher", ctx.ids.teacher)]:
        query = f"?scope={scope}&ref_id={ref}&week={week}"
        assert "SCHED-C1" in ctx.client.get(ROOT + "/timetable" + query).text
        printed = ctx.client.get(ROOT + "/timetable/print" + query)
        assert (
            printed.status_code == 200
            and "Print / Save PDF" in printed.text
            and "script-src 'self'" in printed.headers["Content-Security-Policy"]
        )
        exported = ctx.client.get(ROOT + "/timetable/export.csv" + query)
        assert exported.status_code == 200 and exported.data.startswith(b"\xef\xbb\xbf")
        assert "no-store" in exported.headers["Cache-Control"]
        rows = list(csv.DictReader(io.StringIO(exported.data.decode("utf-8-sig"))))
        assert (
            len(rows) == 1
            and rows[0]["class_code"] == "SCHED-C1"
            and "phone" not in rows[0]
        )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        audit = (
            store.query(AuditLog)
            .filter_by(target_type="timetable_slots", action="CREATE")
            .one()
        )
        assert audit.after_data["start_time"] == "08:00:00"
        assert (
            store.query(AuditLog)
            .filter_by(reason="Weekly timetable CSV generated for release")
            .count()
            == 2
        )


@pytest.mark.parametrize(
    "which,assignment,room,message",
    [
        ("teacher", 1, "room2", "Teacher conflict"),
        ("room", 3, "room", "Classroom conflict"),
        ("class", 2, "room2", "Class section conflict"),
    ],
)
def test_three_conflicts_describe_class_subject_room_time(
    ctx, which, assignment, room, message
):
    created_slot(ctx)
    response = submit(
        ctx,
        {
            "assignment_id": ctx.ids.assignments[assignment],
            "classroom_id": getattr(ctx.ids, room),
            "start_time": "08:30",
            "end_time": "09:30",
        },
    )
    assert response.status_code == 409 and message in response.text
    assert (
        "SCHED-C1" in response.text
        and "DEMO-MATH" in response.text
        and "DEMO-R1" in response.text
        and "08:00–09:00" in response.text
    )


@pytest.mark.parametrize(
    "changes",
    [{"start_time": "09:00", "end_time": "10:00"}, {"weekday": 1}, {"first": "LATER"}],
)
def test_adjacency_other_day_disjoint_dates(ctx, changes):
    end = date(ctx.first.year, 3, 1)
    assert (
        submit(ctx, {"last": (end - timedelta(days=1)).isoformat()}).status_code == 303
    )
    if changes.get("first") == "LATER":
        changes = {"first": end.isoformat()}
    assert submit(ctx, changes).status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        slots = store.scalars(
            select(TimetableSlot)
            .where(TimetableSlot.teaching_assignment_id == ctx.ids.assignments[0])
            .order_by(TimetableSlot.id)
        ).all()
    assert len(slots) == 2
    if "start_time" in changes:
        assert (
            slots[0].start_time,
            slots[0].end_time,
            slots[1].start_time,
            slots[1].end_time,
        ) == (time(8), time(9), time(9), time(10))
    if "weekday" in changes:
        assert (slots[0].weekday, slots[1].weekday) == (0, 1)


def test_intersection_without_shared_weekday_is_not_conflict(ctx):
    monday = service.week_start(ctx.first) + timedelta(days=7)
    first = monday + timedelta(days=1)  # Tue..Fri contains Wednesday.
    assert (
        submit(
            ctx,
            {
                "weekday": 2,
                "first": first.isoformat(),
                "last": (first + timedelta(days=2)).isoformat(),
            },
        ).status_code
        == 303
    )
    # Thu..next Thu contains the next Wednesday; shared Thu has no Wednesday.
    assert (
        submit(
            ctx,
            {
                "weekday": 2,
                "first": (first + timedelta(days=2)).isoformat(),
                "last": (first + timedelta(days=8)).isoformat(),
            },
        ).status_code
        == 303
    )


@pytest.mark.parametrize(
    "changes,code",
    [
        ({"start_time": "09:00", "end_time": "09:00"}, 400),
        ({"start_time": "23:00", "end_time": "01:00"}, 400),
        ({"weekday": 7}, 422),
        ({"start_time": "bad"}, 422),
        ({"first": ""}, 422),
        ({"first": "2000-01-01"}, 409),
        ({"last": "2000-01-01"}, 400),
        ({"assignment_id": 9223372036854775808}, 422),
        ({"classroom_id": 0}, 422),
    ],
)
def test_invalid_boundaries(ctx, changes, code):
    assert submit(ctx, changes).status_code == code


def test_interval_with_no_weekday_and_outside_assignment(ctx):
    monday = service.week_start(ctx.first) + timedelta(days=7)
    assert (
        submit(
            ctx,
            {
                "weekday": 0,
                "first": (monday + timedelta(days=1)).isoformat(),
                "last": (monday + timedelta(days=2)).isoformat(),
            },
        ).status_code
        == 409
    )
    assert submit(ctx, {"last": ctx.end.isoformat()}).status_code == 409


def test_advisory_check_ajax_uses_csrf_and_saves_nothing(ctx):
    data = values(ctx)
    data.update(intent="check", csrf_token=csrf(ctx.client, ROOT + "/timetable/new"))
    response = ctx.client.post(
        ROOT + "/timetable/new", data=data, headers={"Accept": "application/json"}
    )
    assert response.status_code == 200 and response.json["valid"] is True
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(TimetableSlot).count() == 1  # fixture historical slot only
    assert submit(ctx).status_code == 303
    response = ctx.client.post(
        ROOT + "/timetable/new", data=data, headers={"Accept": "application/json"}
    )
    assert (
        response.status_code == 409
        and response.json["valid"] is False
        and "Teacher conflict" in response.json["errors"][0]
    )
    data.pop("csrf_token")
    assert (
        ctx.client.post(
            ROOT + "/timetable/new", data=data, headers={"Accept": "application/json"}
        ).status_code
        == 400
    )


def test_public_validator_checks_matching_ids_and_exclusion(ctx):
    slot_id, _ = created_slot(ctx)
    cookie = ctx.client.get_cookie("session").value
    with ctx.env.app.test_request_context(
        "/",
        headers={
            "Cookie": f"session={cookie}",
            "User-Agent": ctx.client.environ_base.get("HTTP_USER_AGENT", ""),
        },
    ):
        args = (
            ctx.ids.term,
            ctx.ids.section,
            ctx.ids.subject,
            ctx.ids.teacher,
            ctx.ids.room,
            0,
            time(8),
            time(9),
        )
        assert service.validate_timetable_slot(*args, exclude_slot_id=slot_id) == []
        assert "Teacher conflict" in service.validate_timetable_slot(*args)[0]
        assert (
            "does not belong"
            in service.validate_timetable_slot(ctx.f.term.id, *args[1:])[0]
        )
        assert service.validate_timetable_slot(
            ctx.ids.term, ctx.ids.section, 999999, *args[3:]
        )


@pytest.mark.parametrize("target", ["term", "room", "teacher", "subject"])
def test_live_ineligibility_blocks_save(ctx, target):
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        if target == "term":
            store.get(Term, ctx.ids.term).status = "locked"
        elif target == "room":
            store.get(Classroom, ctx.ids.room).is_active = False
        elif target == "teacher":
            store.get(TeacherProfile, ctx.ids.teacher).is_active = False
        else:
            store.get(Subject, ctx.ids.subject).is_active = False
    assert submit(ctx).status_code == 409


def test_room_must_fit_whole_class_and_wrong_assignment_exclusion(ctx):
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        room = Classroom(
            room_code="TOO-SMALL", label="Small synthetic room", capacity=1
        )
        store.add(room)
        store.flush()
        room_id = room.id
    assert submit(ctx, {"classroom_id": room_id}).status_code == 409
    slot_id, version = created_slot(ctx)
    assert (
        edit_values(
            ctx, slot_id, version, assignment_id=ctx.ids.assignments[1]
        ).status_code
        == 409
    )


def test_future_revision_closes_prefix_and_links_new_slot(ctx):
    slot_id, version = created_slot(ctx)
    effective = date(ctx.first.year, 4, 1)
    assert edit_values(ctx, slot_id, version).status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        old = store.get(TimetableSlot, slot_id)
        new = store.scalar(
            select(TimetableSlot).where(TimetableSlot.replaces_slot_id == slot_id)
        )
        assert (
            old.end_exclusive == effective
            and old.start_time == time(8)
            and old.status == "active"
        )
        assert (
            new.start_date == effective
            and new.end_exclusive == ctx.end
            and new.start_time == time(10)
        )
        current_version = old.version
    assert edit_values(ctx, slot_id, version).status_code == 409
    assert edit_values(ctx, slot_id, current_version).status_code == 409
    assert (
        "08:00"
        in ctx.client.get(
            f"{ROOT}/timetable?scope=class&ref_id={ctx.ids.section}&week={ctx.first + timedelta(days=7)}"
        ).text
    )
    after = ctx.client.get(
        f"{ROOT}/timetable?scope=class&ref_id={ctx.ids.section}&week={effective + timedelta(days=7)}"
    ).text
    assert "10:00" in after and "08:00" not in after


def test_whole_future_replacement_and_retirement_free_resources(ctx):
    slot_id, version = created_slot(ctx)
    assert (
        edit_values(ctx, slot_id, version, first=ctx.first.isoformat()).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.get(TimetableSlot, slot_id).status == "retired"
        new = store.scalar(
            select(TimetableSlot).where(TimetableSlot.replaces_slot_id == slot_id)
        )
        new_id, new_version = new.id, new.version
    assert submit(ctx).status_code == 303  # original 08:00 resource is now free
    path = f"{ROOT}/timetable/{new_id}/end"
    assert (
        post(
            ctx.client,
            path,
            {
                "expected_version": new_version,
                "effective_date": ctx.first.isoformat(),
                "confirmed": "y",
            },
        ).status_code
        == 303
    )
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.get(TimetableSlot, new_id).status == "retired"
        assert (
            store.query(TimetableSlot).count() == 4
        )  # retained predecessor, replacement and newly created slot, fixture


def test_future_end_preserves_prefix_and_confirmation(ctx):
    slot_id, version = created_slot(ctx)
    path = f"{ROOT}/timetable/{slot_id}/end"
    data = {
        "expected_version": version,
        "effective_date": date(ctx.first.year, 4, 1).isoformat(),
    }
    assert post(ctx.client, path, data).status_code == 422
    assert post(ctx.client, path, {**data, "confirmed": "y"}).status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        slot = store.get(TimetableSlot, slot_id)
        assert slot.status == "active" and slot.end_exclusive == date(
            ctx.first.year, 4, 1
        )
    assert ctx.client.post(path, data={"confirmed": "y"}).status_code == 400


def concurrent_posts(ctx, paths, data):
    nonce = csrf(ctx.client, paths[0])
    cookie = ctx.client.get_cookie("session").value

    def worker(path):
        client = ctx.env.app.test_client()
        client.set_cookie("session", cookie)
        return client.post(path, data={**data, "csrf_token": nonce}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        return sorted(pool.map(worker, paths))


def test_concurrent_conflicting_creates_only_one_succeeds(ctx):
    assert concurrent_posts(ctx, [ROOT + "/timetable/new"] * 2, values(ctx)) == [
        303,
        409,
    ]
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.query(TimetableSlot).count() == 2


def test_concurrent_revision_stale_version_rejected(ctx):
    slot_id, version = created_slot(ctx)
    data = values(ctx)
    data.update(
        expected_version=version,
        first=date(ctx.first.year, 4, 1).isoformat(),
        start_time="10:00",
        end_time="11:00",
    )
    assert concurrent_posts(ctx, [f"{ROOT}/timetable/{slot_id}/edit"] * 2, data) == [
        303,
        409,
    ]
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert (
            store.query(TimetableSlot).filter_by(replaces_slot_id=slot_id).count() == 1
        )


def test_failed_revision_rolls_back_prefix_and_audit(ctx, monkeypatch):
    slot_id, version = created_slot(ctx)
    original = academic_service.audit

    def failed(store, actor, row, action, *args, **kwargs):
        if isinstance(row, TimetableSlot) and action == "CREATE":
            raise IntegrityError("synthetic audit failure", {}, Exception())
        return original(store, actor, row, action, *args, **kwargs)

    monkeypatch.setattr(academic_service, "audit", failed)
    assert edit_values(ctx, slot_id, version).status_code == 409
    with ctx.env.app.app_context(), Session(db.engine) as store:
        old = store.get(TimetableSlot, slot_id)
        assert old.end_exclusive == ctx.end and old.version == version
        assert store.query(TimetableSlot).count() == 2
        assert (
            store.query(AuditLog)
            .filter_by(target_type="timetable_slots", action="UPDATE")
            .count()
            == 0
        )


def test_conflicting_revision_leaves_original_unchanged(ctx):
    slot_id, version = created_slot(ctx)
    assert submit(ctx, {"start_time": "10:00", "end_time": "11:00"}).status_code == 303
    assert edit_values(ctx, slot_id, version).status_code == 409
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert store.get(TimetableSlot, slot_id).end_exclusive == ctx.end


def test_assignments_created_explicitly_audited_and_primary_overlap_rejected(ctx):
    # Third subject keeps existing fixture assignments independent.
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        subject = Subject(
            code="SCHED-NEW", name_kh="វិទ្យាសាស្ត្រសាកល្បង", name_en="Synthetic Science"
        )
        store.add(subject)
        store.flush()
        subject_id = subject.id
        store.add(
            CurriculumSubject(curriculum_id=ctx.ids.curriculum, subject_id=subject_id)
        )
    path = ROOT + "/assignments/new"
    data = {
        "class_section_id": ctx.ids.section,
        "subject_id": subject_id,
        "teacher_id": ctx.ids.teacher,
        "first": ctx.first.isoformat(),
        "last": (ctx.end - timedelta(days=1)).isoformat(),
        "confirmed": "y",
    }
    assert post(ctx.client, path, data).status_code == 303
    assert post(ctx.client, path, data).status_code == 409
    assert "SCHED-NEW" in ctx.client.get(ROOT + "/assignments").text
    with ctx.env.app.app_context(), Session(db.engine) as store:
        assert (
            store.query(AuditLog)
            .filter_by(target_type="teaching_assignments", action="CREATE")
            .count()
            == 1
        )


@pytest.mark.parametrize("role", ["super_admin", "teacher", "student", "parent"])
def test_nonacademic_roles_denied_every_view_and_mutation(ctx, role):
    slot_id, _ = created_slot(ctx)
    if role == "super_admin":
        _, client, _ = enrolled(ctx.env, role)
    else:
        client, _ = sign_in(ctx.env, account(ctx.env, role))
    nonce = csrf(client, "/change-password")
    for path in [
        "/assignments",
        "/assignments/new",
        "/timetable",
        "/timetable/new",
        f"/timetable/{slot_id}/edit",
        f"/timetable/{slot_id}/end",
        "/timetable/print",
        "/timetable/export.csv",
    ]:
        assert client.get(ROOT + path).status_code == 403
    assert (
        client.post(
            ROOT + "/timetable/new", data={**values(ctx), "csrf_token": nonce}
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{ROOT}/timetable/{slot_id}/end", data={"csrf_token": nonce}
        ).status_code
        == 403
    )


def test_bad_scope_missing_objects_and_anonymous(ctx):
    for query in [
        "?scope=all",
        "?scope=teacher&ref_id=-1",
        "?week=9999-12-31",
        "?week=nope",
    ]:
        assert ctx.client.get(ROOT + "/timetable" + query).status_code == 400
    assert (
        ctx.client.get(ROOT + "/timetable?scope=class&ref_id=999999").status_code == 404
    )
    assert (
        ctx.client.get(ROOT + "/timetable/9223372036854775808/edit").status_code == 403
    )
    client = ctx.env.app.test_client()
    assert client.get(ROOT + "/timetable", headers=HTML).status_code == 302


def test_print_and_export_fail_closed_when_audit_unavailable(ctx, monkeypatch):
    created_slot(ctx)

    def failed(*args, **kwargs):
        raise IntegrityError("synthetic unavailable", {}, Exception())

    monkeypatch.setattr(service, "log_audit", failed)
    query = f"?scope=class&ref_id={ctx.ids.section}&week={ctx.first}"
    for suffix in ["/print", "/export.csv"]:
        response = ctx.client.get(ROOT + "/timetable" + suffix + query)
        assert response.status_code == 503 and b"SCHED-C1" not in response.data


def test_csv_formula_safe_html_escaped_names(ctx):
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        store.get(Subject, ctx.ids.subject).name_en = ' =HYPERLINK("synthetic")'
        store.get(
            TeacherProfile, ctx.ids.teacher
        ).full_name_kh = "<script>bad()</script>"
    response = submit(ctx)
    assert response.status_code == 303
    assert "&lt;script&gt;" in ctx.client.get(response.location).text
    query = (
        f"?scope=class&ref_id={ctx.ids.section}&week={ctx.first + timedelta(days=7)}"
    )
    rows = list(
        csv.DictReader(
            io.StringIO(
                ctx.client.get(ROOT + "/timetable/export.csv" + query).data.decode(
                    "utf-8-sig"
                )
            )
        )
    )
    assert rows[0]["subject_name_en"].startswith("' =")


def test_database_prevents_history_rewrite_and_retired_resurrection(ctx):
    slot_id, version = created_slot(ctx)
    with (
        ctx.env.app.app_context(),
        Session(db.engine) as store,
        pytest.raises(IntegrityError),
    ):
        store.execute(
            text("UPDATE timetable_slots SET start_time='07:00' WHERE id=:id"),
            {"id": slot_id},
        )
        store.commit()
    assert (
        post(
            ctx.client,
            f"{ROOT}/timetable/{slot_id}/end",
            {
                "expected_version": version,
                "effective_date": ctx.first.isoformat(),
                "confirmed": "y",
            },
        ).status_code
        == 303
    )
    with (
        ctx.env.app.app_context(),
        Session(db.engine) as store,
        pytest.raises(IntegrityError),
    ):
        store.execute(
            text("UPDATE timetable_slots SET status='active' WHERE id=:id"),
            {"id": slot_id},
        )
        store.commit()


def test_migration_preserves_rows_and_refuses_linked_history(ctx, monkeypatch):
    slot_id, version = created_slot(ctx)
    monkeypatch.setenv("SMS_MIGRATION_DATABASE_URL", ctx.env.model_db[2])
    db.session.remove()
    with ctx.env.app.app_context():
        downgrade(revision="0006")
        upgrade()
        with Session(db.engine) as store:
            assert store.get(TimetableSlot, slot_id).version == version
    assert edit_values(ctx, slot_id, version).status_code == 303
    with ctx.env.app.app_context(), pytest.raises(DBAPIError) as error:
        downgrade(revision="0006")
    assert (
        error.value.orig.pgcode == "P0001"
        and "revision history" in error.value.orig.diag.message_primary
    )


def test_naive_lesson_time_audit_serialization():
    assert _safe_json(time(8, 30)) == "08:30:00"
    with pytest.raises(ValueError, match="wall-clock"):
        _safe_json(time(8, tzinfo=timezone.utc))


def test_historical_attendance_survives_future_revision(ctx):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from app.models import AttendanceRecord, AttendanceSession, Enrollment

    # Extend the existing synthetic year with a second, non-overlapping term
    # containing the real business date. No future attendance is fabricated.
    today = ctx.env.now[0].astimezone(ZoneInfo("Asia/Phnom_Penh")).date()
    start = ctx.f.term.end_exclusive
    end = date(today.year + 1, 1, 1)
    assert start < today < end - timedelta(days=2)
    with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
        term = Term(
            academic_year_id=ctx.f.term.academic_year_id,
            code="HELD-HISTORY",
            name="Synthetic held lessons",
            start_date=start,
            end_exclusive=end,
            status="open",
        )
        store.add(term)
        store.flush()
        section = ClassSection(
            term_id=term.id,
            curriculum_id=ctx.ids.curriculum,
            code="HISTORY",
            default_room_id=ctx.ids.room,
            max_students=2,
        )
        store.add(section)
        store.flush()
        assignment = TeachingAssignment(
            teacher_id=ctx.ids.teacher,
            class_section_id=section.id,
            curriculum_subject_id=ctx.f.offering.id,
            start_date=start,
            end_exclusive=end,
        )
        store.add(assignment)
        store.flush()
        local_date = today - timedelta(days=1)
        slot = TimetableSlot(
            teaching_assignment_id=assignment.id,
            classroom_id=ctx.ids.room,
            weekday=local_date.weekday(),
            start_time=time(8),
            end_time=time(9),
            start_date=start,
            end_exclusive=end,
        )
        store.add(slot)
        store.flush()
        placement = Enrollment(
            student_id=ctx.f.student.id,
            class_section_id=section.id,
            start_date=start,
            end_exclusive=end,
            created_by=ctx.user.id,
            reason="Synthetic historical evidence",
        )
        store.add(placement)
        store.flush()
        occurrence = AttendanceSession(
            timetable_slot_id=slot.id,
            local_date=local_date,
            scheduled_end_at=datetime.combine(
                local_date, time(9), tzinfo=ZoneInfo("Asia/Phnom_Penh")
            ),
        )
        store.add(occurrence)
        store.flush()
        mark = AttendanceRecord(
            attendance_session_id=occurrence.id,
            enrollment_id=placement.id,
            status="present",
        )
        store.add(mark)
        store.flush()
        ids = (slot.id, slot.version, assignment.id, occurrence.id, mark.id)
        expected = (occurrence.local_date, occurrence.scheduled_end_at, mark.version)
    effective = today + timedelta(days=1)
    response = post(
        ctx.client,
        f"{ROOT}/timetable/{ids[0]}/edit",
        {
            "expected_version": ids[1],
            "assignment_id": ids[2],
            "classroom_id": ctx.ids.room,
            "weekday": local_date.weekday(),
            "start_time": "10:00",
            "end_time": "11:00",
            "first": effective.isoformat(),
            "last": (end - timedelta(days=1)).isoformat(),
        },
    )
    assert response.status_code == 303
    with ctx.env.app.app_context(), Session(db.engine) as store:
        occurrence = store.get(AttendanceSession, ids[3])
        mark = store.get(AttendanceRecord, ids[4])
        assert (
            occurrence.local_date,
            occurrence.scheduled_end_at,
            mark.version,
        ) == expected
        assert mark.status == "present" and occurrence.timetable_slot_id == ids[0]
        assert store.get(TimetableSlot, ids[0]).end_exclusive == effective
    with (
        ctx.env.app.app_context(),
        Session(db.engine) as store,
        pytest.raises(IntegrityError),
    ):
        store.execute(
            text("UPDATE timetable_slots SET end_exclusive=:day WHERE id=:id"),
            {"day": local_date, "id": ids[0]},
        )
        store.commit()


def test_cross_term_teacher_collision_uses_global_query(ctx):
    # Current K12 schema forbids overlapping terms. For this isolated extension
    # probe only, the owner relaxes that constraint, seeds an overlapping term,
    # then restores the exact constraint and clears its synthetic database.
    from psycopg2 import sql

    created_slot(ctx)
    cluster = ctx.env.model_db[0]
    db.session.remove()
    with cluster.connect() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname='ex_terms_k12_dates'"
        )
        definition = cur.fetchone()[0]
        cur.execute("ALTER TABLE terms DROP CONSTRAINT ex_terms_k12_dates")
    try:
        with ctx.env.app.app_context(), Session(db.engine) as store, store.begin():
            term = Term(
                academic_year_id=ctx.ids.year,
                code="OVERLAP-PROBE",
                name="Owner-only overlap test",
                start_date=ctx.first,
                end_exclusive=ctx.end,
            )
            store.add(term)
            store.flush()
            section = ClassSection(
                term_id=term.id,
                curriculum_id=ctx.ids.curriculum,
                code="OTHER-TERM",
                default_room_id=ctx.ids.room2,
                max_students=2,
            )
            store.add(section)
            store.flush()
            assignment = TeachingAssignment(
                teacher_id=ctx.ids.teacher,
                class_section_id=section.id,
                curriculum_subject_id=ctx.f.offering.id,
                start_date=ctx.first,
                end_exclusive=ctx.end,
            )
            store.add(assignment)
            store.flush()
            assignment_id = assignment.id
        response = submit(
            ctx, {"assignment_id": assignment_id, "classroom_id": ctx.ids.room2}
        )
        assert (
            response.status_code == 409
            and "Teacher conflict" in response.text
            and "SCHED-S1" in response.text
        )
        # The database trigger independently rejects the cross-term collision.
        with (
            ctx.env.app.app_context(),
            Session(db.engine) as store,
            pytest.raises(IntegrityError),
        ):
            store.add(
                TimetableSlot(
                    teaching_assignment_id=assignment_id,
                    classroom_id=ctx.ids.room2,
                    weekday=0,
                    start_time=time(8),
                    end_time=time(9),
                    start_date=ctx.first,
                    end_exclusive=ctx.end,
                )
            )
            store.commit()
    finally:
        db.session.remove()
        with cluster.connect() as conn, conn.cursor() as cur:
            cur.execute(
                sql.SQL("TRUNCATE {} RESTART IDENTITY").format(
                    sql.SQL(", ").join(
                        sql.Identifier(t) for t in sorted(db.metadata.tables)
                    )
                )
            )
            cur.execute(
                sql.SQL(
                    "ALTER TABLE terms ADD CONSTRAINT ex_terms_k12_dates {}"
                ).format(sql.SQL(definition))
            )
