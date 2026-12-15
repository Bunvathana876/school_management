"""Attendance session sheets, teacher weekly views, opening, and mark submission."""

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import func, select
from werkzeug.exceptions import BadRequest, Conflict, Forbidden

from app.models import (
    AttendanceRecord,
    AttendanceSession,
    ClassSection,
    StudentProfile,
    TeacherProfile,
    TeachingAssignment,
    Term,
    TimetableSlot,
)
from app.security import policies, sessions
from app.services import academic_service as academic
from app.services import schedule_service as schedule
from app.services.attendance_service.common import (
    MARKS,
    MAX_ROSTER,
    ZONE,
    _details,
    _effective,
    _policy,
    _read_audit,
    _roster,
    _text,
    transaction,
)
from app.services.attendance_service.common import log_audit


def _sheet(store, actor, data):
    occurrence = data.occurrence
    records = (
        store.scalars(
            select(AttendanceRecord).where(
                AttendanceRecord.attendance_session_id == occurrence.id
            )
        ).all()
        if occurrence
        else []
    )
    effective = _effective(store, records)
    by_enrollment = {r.enrollment_id: r for r in records}
    rows = []
    for enrollment, student in _roster(store, data.section.id, data.date):
        record = by_enrollment.get(enrollment.id)
        current = (
            effective[record.id]
            if record
            else SimpleNamespace(status="unmarked", remark=None, correction_id=None)
        )
        rows.append(
            SimpleNamespace(
                enrollment_id=enrollment.id,
                student_id=student.id,
                student_code=student.student_code,
                name_kh=student.full_name_kh,
                name_en=student.full_name_en,
                record=record,
                current=current,
            )
        )
    policy, message, deadline = None, None, None
    try:
        policy = _policy(store, data.term, occurrence)
        deadline = datetime.combine(
            data.date, data.slot.end_time, tzinfo=ZONE
        ) + timedelta(hours=policy.attendance_rules["edit_window_hours"])
    except Conflict as exc:
        message = exc.description
    can_open = (
        actor.role == "teacher"
        and policy is not None
        and policies.can_teacher_manage_slot(
            actor,
            data.slot.id,
            session_date=data.date,
            action="open_attendance",
            now=sessions.now_utc(),
            session=store,
        )
    )
    can_edit = (
        actor.role == "teacher"
        and policy is not None
        and policies.can_teacher_manage_slot(
            actor,
            data.slot.id,
            session_date=data.date,
            action="mark_attendance",
            now=sessions.now_utc(),
            session=store,
        )
    )
    if occurrence and any(r.record is None for r in rows):
        can_open = can_edit and occurrence.status == "draft"
        can_edit = False
        if not message:
            message = "The dated roster has new enrollment records. Reconfirm the lesson to refresh its draft; new students will remain unmarked."
    correction_available = (
        actor.role == "academic_admin"
        and occurrence is not None
        and occurrence.status in {"submitted", "locked"}
        and data.term.status == "open"
        and policy is not None
        and (occurrence.status == "locked" or sessions.now_utc() >= deadline)
    )
    _read_audit(
        store,
        actor,
        "attendance_sessions",
        occurrence.id if occurrence else None,
        "Dated attendance roster viewed",
    )
    return {
        "data": data,
        "rows": rows,
        "policy": policy,
        "policy_error": message,
        "deadline": deadline,
        "can_open": can_open,
        "can_edit": can_edit,
        "correction_available": correction_available,
        "expired": deadline is not None and sessions.now_utc() >= deadline,
    }


def teacher_sheet(slot_id, day):
    with transaction("teacher") as (store, actor):
        return _sheet(store, actor, _details(store, actor, slot_id, day))


def admin_sheet(session_id):
    with transaction("academic_admin") as (store, actor):
        row = academic.get_row(store, AttendanceSession, schedule._id(session_id))
        return _sheet(
            store, actor, _details(store, actor, row.timetable_slot_id, row.local_date)
        )


def open_occurrence(slot_id, day, confirmed):
    if confirmed is not True:
        raise BadRequest(
            "Confirm that this scheduled lesson is held and is not cancelled or a holiday."
        )
    with transaction("teacher") as (store, actor):
        data = _details(store, actor, slot_id, day)
        policy = _policy(store, data.term, data.occurrence)
        if not policies.can_teacher_manage_slot(
            actor,
            slot_id,
            session_date=day,
            action="mark_attendance" if data.occurrence else "open_attendance",
            now=sessions.now_utc(),
            session=store,
        ):
            raise Forbidden()
        roster = _roster(store, data.section.id, day)
        if not roster:
            raise Conflict("There are no eligible enrollment records for this date.")
        if data.occurrence and data.occurrence.status != "draft":
            raise Conflict("Only a draft roster can be refreshed.")
        occurrence = data.occurrence or AttendanceSession(
            timetable_slot_id=slot_id,
            grading_policy_id=policy.id,
            local_date=day,
            scheduled_end_at=datetime.combine(
                day, data.slot.end_time, tzinfo=ZONE
            ).astimezone(timezone.utc),
        )
        store.add(occurrence)
        store.flush()
        existing = set(
            store.scalars(
                select(AttendanceRecord.enrollment_id).where(
                    AttendanceRecord.attendance_session_id == occurrence.id
                )
            )
        )
        for enrollment, _ in roster:
            if enrollment.id in existing:
                continue
            record = AttendanceRecord(
                attendance_session_id=occurrence.id,
                enrollment_id=enrollment.id,
                status="unmarked",
            )
            store.add(record)
            store.flush()
            _mark_audit(
                store,
                actor,
                record,
                "CREATE",
                None,
                SimpleNamespace(status="unmarked", remark=None, correction_id=None),
                "Explicitly opened roster; student remains unmarked",
            )
        before = academic.snapshot(occurrence) if data.occurrence else None
        if data.occurrence and len(existing) != len(roster):
            occurrence.updated_at = sessions.now_utc()
            store.flush()
        if data.occurrence and len(existing) == len(roster):
            return occurrence.id
        academic.audit(
            store,
            actor,
            occurrence,
            "UPDATE" if data.occurrence else "CREATE",
            before,
            reason="Teacher confirmed scheduled lesson held; holiday/cancellation checked",
        )
        return occurrence.id


def _mark_payload(record, value):
    return {
        "attendance_session_id": record.attendance_session_id,
        "enrollment_id": record.enrollment_id,
        "status": value.status,
        "has_remark": bool(value.remark),
        "correction_id": value.correction_id,
    }


def _mark_audit(store, actor, record, action, before, after, reason):
    log_audit(
        actor.id,
        action,
        "attendance_records",
        record.id,
        old_data=_mark_payload(record, before) if before else None,
        new_data=_mark_payload(record, after),
        session=store,
        reason=reason,
    )


def save_attendance(
    slot_id, day, expected_version, marks, *, submit=False, confirmed=False
):
    if type(marks) is not list or len(marks) > MAX_ROSTER:
        raise BadRequest("Invalid roster.")
    with transaction("teacher") as (store, actor):
        data = _details(store, actor, slot_id, day)
        occurrence = data.occurrence
        if occurrence is None:
            raise Conflict("Open and confirm the lesson before marking its roster.")
        _policy(store, data.term, occurrence)
        if not policies.can_teacher_manage_slot(
            actor,
            slot_id,
            session_date=day,
            action="mark_attendance",
            now=sessions.now_utc(),
            session=store,
        ):
            raise Forbidden()
        academic.version_check(occurrence, expected_version)
        if occurrence.status == "submitted" and not submit:
            raise Conflict("A submitted roster cannot return to draft.")
        if submit and confirmed is not True:
            raise BadRequest("Confirm that every student's mark has been reviewed.")
        roster = _roster(store, data.section.id, day)
        records = store.scalars(
            select(AttendanceRecord).where(
                AttendanceRecord.attendance_session_id == occurrence.id
            )
        ).all()
        by_enrollment = {r.enrollment_id: r for r in records}
        keys = [m.get("enrollment_id") for m in marks if isinstance(m, dict)]
        if (
            len(keys) != len(marks)
            or any(type(k) is not int for k in keys)
            or len(set(keys)) != len(keys)
            or set(keys) != {e.id for e, _ in roster}
            or set(keys) != set(by_enrollment)
        ):
            raise Conflict(
                "The dated roster changed or contains foreign/duplicate students. Reload before saving."
            )
        before_session = academic.snapshot(occurrence)
        for value in marks:
            record = by_enrollment[value["enrollment_id"]]
            academic.version_check(record, value.get("expected_version"))
            status = value.get("status")
            if status not in MARKS or submit and status == "unmarked":
                raise BadRequest(
                    "Submission requires a complete explicitly marked roster."
                )
            remark = _text(value.get("remark"))
            if (record.status, record.remark) != (status, remark):
                before = SimpleNamespace(
                    status=record.status, remark=record.remark, correction_id=None
                )
                record.status, record.remark = status, remark
                store.flush()
                _mark_audit(
                    store,
                    actor,
                    record,
                    "UPDATE",
                    before,
                    SimpleNamespace(status=status, remark=remark, correction_id=None),
                    "Teacher reviewed dated attendance",
                )
        if submit:
            if occurrence.status == "draft":
                occurrence.submitted_by = actor.id
                occurrence.submitted_at = sessions.now_utc()
            occurrence.status = "submitted"
        occurrence.updated_at = sessions.now_utc()
        store.flush()
        academic.audit(
            store,
            actor,
            occurrence,
            "UPDATE",
            before_session,
            "Complete roster explicitly submitted"
            if submit
            else "Attendance draft saved; excluded from rates",
        )
        return occurrence.id


def teacher_week(day):
    first = schedule.week_start(day)
    end = first + timedelta(days=7)
    now = sessions.now_utc()
    with transaction("teacher") as (store, actor):
        rows = store.execute(
            schedule._joined()
            .where(
                TeacherProfile.user_id == actor.id,
                TeacherProfile.is_active.is_(True),
                TeacherProfile.deleted_at.is_(None),
                TeachingAssignment.status == "active",
                ClassSection.status == "active",
                TimetableSlot.status == "active",
                TimetableSlot.start_date < end,
                TimetableSlot.end_exclusive > first,
            )
            .order_by(TimetableSlot.start_time, TimetableSlot.id)
            .limit(501)
        ).all()
        if len(rows) > 500:
            raise Conflict("This week exceeds the timetable display limit.")
        occurrences = store.scalars(
            select(AttendanceSession).where(
                AttendanceSession.timetable_slot_id.in_([r[0].id for r in rows]),
                AttendanceSession.local_date >= first,
                AttendanceSession.local_date < end,
            )
        ).all()
        by_key = {(s.timetable_slot_id, s.local_date): s for s in occurrences}
        days = [
            {"name": name, "date": first + timedelta(days=i), "lessons": []}
            for i, name in enumerate(schedule.DAYS)
        ]
        for slot, assignment, section, subject, teacher, room, term in rows:
            day_date = first + timedelta(days=slot.weekday)
            if not policies.can_teacher_manage_slot(
                actor,
                slot.id,
                session_date=day_date,
                action="view",
                now=now,
                session=store,
            ):
                continue
            occurrence = by_key.get((slot.id, day_date))
            available = day_date <= academic.today()
            days[slot.weekday]["lessons"].append(
                SimpleNamespace(
                    slot=slot,
                    section=section,
                    subject=subject,
                    room=room,
                    term=term,
                    occurrence=occurrence,
                    date=day_date,
                    available=available,
                    today=day_date == academic.today(),
                    status=occurrence.status if occurrence else "not opened",
                )
            )
        _read_audit(
            store,
            actor,
            "timetable_slots",
            None,
            "Teacher viewed own weekly teaching schedule",
        )
        return {"days": days, "week": first, "today": academic.today()}


def list_sessions(page=1):
    if type(page) is not int or not 1 <= page <= 100000:
        raise BadRequest("Invalid page.")
    with transaction("academic_admin") as (store, actor):
        query = (
            select(AttendanceSession, ClassSection)
            .join(
                TimetableSlot, TimetableSlot.id == AttendanceSession.timetable_slot_id
            )
            .join(
                TeachingAssignment,
                TeachingAssignment.id == TimetableSlot.teaching_assignment_id,
            )
            .join(ClassSection, ClassSection.id == TeachingAssignment.class_section_id)
        )
        total = store.scalar(select(func.count()).select_from(query.subquery()))
        rows = store.execute(
            query.order_by(
                AttendanceSession.local_date.desc(), AttendanceSession.id.desc()
            )
            .offset((page - 1) * 25)
            .limit(25)
        ).all()
        _read_audit(
            store,
            actor,
            "attendance_sessions",
            None,
            "Academic administrator reviewed attendance sessions",
        )
        return rows, total
