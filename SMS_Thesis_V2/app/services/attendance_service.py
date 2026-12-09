"""Dated attendance, explicit submission, immutable amendments and scoped rates."""

import unicodedata
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from types import SimpleNamespace

from flask import request
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from werkzeug.exceptions import BadRequest, Conflict, Forbidden

from app.extensions import db
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    ClassSection,
    CorrectionRequest,
    Enrollment,
    GradingPolicy,
    StudentProfile,
    TeacherProfile,
    TeachingAssignment,
    Term,
    TimetableSlot,
)
from app.security import policies, sessions
from app.services import academic_service as academic
from app.services import schedule_service as schedule
from app.services.audit_service import log_audit

ZONE = policies.BUSINESS_ZONE
MARKS = ("unmarked", "present", "absent", "late", "excused")
MAX_ROSTER = 500
CORRECTION_ACTION = "academic.attendance.correction"


def transaction(*roles, **kwargs):
    return sessions.authorized_transaction(
        *roles, object_check=lambda actor, store: True, **kwargs
    )


def requested_date():
    raw = request.args.get("date")
    try:
        return date.fromisoformat(raw) if raw else academic.today()
    except (TypeError, ValueError):
        raise BadRequest("Choose a valid lesson date (YYYY-MM-DD).") from None


def teacher_slot_scope(actor, slot_id):
    return policies.can_teacher_manage_slot(
        actor,
        slot_id,
        session_date=requested_date(),
        action="view",
        now=sessions.now_utc(),
    )


def admin_session_scope(actor, session_id):
    return academic.row_scope(actor, AttendanceSession, session_id)


def admin_record_scope(actor, record_id):
    return academic.row_scope(actor, AttendanceRecord, record_id)


def correction_scope(actor, correction_id):
    if (
        actor.role != "academic_admin"
        or type(correction_id) is not int
        or not 0 < correction_id < 2**63
    ):
        return False
    with Session(db.engine) as store:
        return (
            store.scalar(
                select(CorrectionRequest.id).where(
                    CorrectionRequest.id == correction_id,
                    CorrectionRequest.target_table == "attendance_records",
                    CorrectionRequest.initiator_id == actor.id,
                    CorrectionRequest.initiator_auth_version == actor.auth_version,
                )
            )
            is not None
        )


def _text(value, *, minimum=0, maximum=500):
    if value is None and minimum == 0:
        return None
    if not isinstance(value, str):
        raise BadRequest("Enter a valid text value.")
    value = value.strip()
    if not minimum <= len(value) <= maximum or any(
        unicodedata.category(c).startswith("C") and c != "\n" for c in value
    ):
        raise BadRequest(f"Use {minimum}–{maximum} ordinary text characters.")
    return value or None


def _policy(store, term, occurrence=None):
    policy = (
        store.get(GradingPolicy, term.grading_policy_id)
        if term.grading_policy_id
        else None
    )
    if (
        policy is None
        or policy.status != "frozen"
        or policy.term_id != term.id
        or occurrence is not None
        and occurrence.grading_policy_id != policy.id
    ):
        raise Conflict(
            "Attendance needs an existing selected frozen term policy. Legacy records without policy provenance require reviewed repair."
        )
    rules = policy.attendance_rules
    if (
        type(rules.get("edit_window_hours")) is not int
        or not 0 < rules["edit_window_hours"] <= 8760
        or type(rules.get("include_excused")) is not bool
        or str(rules.get("late_weight")) not in {"1", "1.0", "1.00"}
    ):
        raise Conflict(
            "The frozen attendance rules must include a valid edit window, explicit excused handling and late_weight=1 for the requested present-plus-late formula. Existing policies are never rewritten here."
        )
    return policy


def _details(store, actor, slot_id, day):
    schedule._id(slot_id)
    if type(day) is not date or day > academic.today():
        raise Conflict("Attendance is available only for today's or earlier lessons.")
    if actor.role == "teacher" and not policies.can_teacher_manage_slot(
        actor,
        slot_id,
        session_date=day,
        action="view",
        now=sessions.now_utc(),
        session=store,
    ):
        raise Forbidden()
    row = store.execute(schedule._joined().where(TimetableSlot.id == slot_id)).first()
    if row is None:
        raise Forbidden()
    slot, assignment, section, subject, teacher, room, term = row
    if not (
        slot.start_date <= day < slot.end_exclusive
        and assignment.start_date <= day < assignment.end_exclusive
        and day.weekday() == slot.weekday
    ):
        raise Conflict("This date is not an occurrence of the assigned lesson.")
    occurrence = store.scalar(
        select(AttendanceSession).where(
            AttendanceSession.timetable_slot_id == slot.id,
            AttendanceSession.local_date == day,
        )
    )
    return SimpleNamespace(
        slot=slot,
        assignment=assignment,
        section=section,
        subject=subject,
        teacher=teacher,
        room=room,
        term=term,
        date=day,
        occurrence=occurrence,
    )


def _roster(store, section_id, day):
    # Historical interval membership survives transfer, completion and profile archival.
    rows = store.execute(
        select(Enrollment, StudentProfile)
        .join(StudentProfile, StudentProfile.id == Enrollment.student_id)
        .where(
            Enrollment.class_section_id == section_id,
            Enrollment.start_date <= day,
            Enrollment.end_exclusive > day,
        )
        .order_by(StudentProfile.student_code)
        .limit(MAX_ROSTER + 1)
    ).all()
    if len(rows) > MAX_ROSTER:
        raise Conflict("This roster exceeds the attendance limit of 500 students.")
    return rows


def _effective(store, records):
    ids = [r.id for r in records]
    amendments = (
        store.scalars(
            select(CorrectionRequest)
            .where(
                CorrectionRequest.target_id.in_(ids),
                CorrectionRequest.status == "applied",
            )
            .order_by(CorrectionRequest.id)
        ).all()
        if ids
        else []
    )
    latest = {c.target_id: c for c in amendments}
    return {
        r.id: SimpleNamespace(
            status=latest[r.id].proposed_change["status"]
            if r.id in latest
            else r.status,
            remark=latest[r.id].proposed_change["remark"]
            if r.id in latest
            else r.remark,
            correction_id=latest[r.id].id if r.id in latest else None,
        )
        for r in records
    }


def _read_audit(store, actor, table, key, reason):
    log_audit(actor.id, "READ", table, key, session=store, reason=reason)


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


def _correction_base(store, record_id):
    record = academic.get_row(store, AttendanceRecord, schedule._id(record_id))
    occurrence = store.get(AttendanceSession, record.attendance_session_id)
    slot = store.get(TimetableSlot, occurrence.timetable_slot_id)
    assignment = store.get(TeachingAssignment, slot.teaching_assignment_id)
    section = store.get(ClassSection, assignment.class_section_id)
    term = store.get(Term, section.term_id)
    policy = _policy(store, term, occurrence)
    if term.status != "open" or occurrence.status not in {"submitted", "locked"}:
        raise Conflict(
            "Corrections require finalized attendance in an unpublished open term. Published/locked terms and cancelled/draft sessions need their separate review workflow."
        )
    deadline = occurrence.scheduled_end_at + timedelta(
        hours=policy.attendance_rules["edit_window_hours"]
    )
    if occurrence.status != "locked" and sessions.now_utc() < deadline:
        raise Conflict(
            "The teacher can still correct this mark within the edit window."
        )
    current = _effective(store, [record])[record.id]
    enrollment = store.get(Enrollment, record.enrollment_id)
    student = store.get(StudentProfile, enrollment.student_id)
    return SimpleNamespace(
        record=record,
        occurrence=occurrence,
        term=term,
        current=current,
        student_code=student.student_code,
        name_kh=student.full_name_kh,
        name_en=student.full_name_en,
        section=section,
    )


def correction_editor(record_id):
    with transaction("academic_admin") as (store, actor):
        data = _correction_base(store, record_id)
        _read_audit(
            store,
            actor,
            "attendance_records",
            record_id,
            "Attendance correction prepared for review",
        )
        return data


def prepare_correction(record_id, data):
    with transaction("academic_admin") as (store, actor):
        if (
            store.scalar(
                select(func.count())
                .select_from(CorrectionRequest)
                .where(
                    CorrectionRequest.initiator_id == actor.id,
                    CorrectionRequest.status == "pending",
                    CorrectionRequest.expires_at > sessions.now_utc(),
                )
            )
            >= 5
        ):
            raise Conflict(
                "At most five pending corrections may be open. Review them or wait for their 15-minute expiry."
            )
        base = _correction_base(store, record_id)
        academic.version_check(base.record, data.get("record_version"))
        academic.version_check(base.occurrence, data.get("session_version"))
        if (data.get("previous_correction_id") or None) != base.current.correction_id:
            raise Conflict("A newer attendance amendment exists. Reload and review it.")
        status, remark = data.get("status"), _text(data.get("remark"))
        reason = _text(data.get("reason"), minimum=10)
        if status not in MARKS[1:]:
            raise BadRequest("Choose an explicit attendance mark.")
        old = {"status": base.current.status, "remark": base.current.remark}
        proposed = {"status": status, "remark": remark}
        if proposed == old:
            raise BadRequest("The proposed mark and remark are unchanged.")
        now = sessions.now_utc()
        row = CorrectionRequest(
            term_id=base.term.id,
            target_table="attendance_records",
            target_id=record_id,
            previous_correction_id=base.current.correction_id,
            expected_record_version=base.record.version,
            expected_session_version=base.occurrence.version,
            old_data=old,
            proposed_change=proposed,
            reason=reason,
            status="pending",
            initiator_id=actor.id,
            initiator_auth_version=actor.auth_version,
            created_at=now,
            expires_at=now + timedelta(minutes=15),
        )
        store.add(row)
        store.flush()
        academic.audit(
            store,
            actor,
            row,
            "CREATE",
            reason="Attendance amendment staged for fresh confirmation",
        )
        return row.id


def _owned_correction(store, actor, correction_id):
    row = academic.get_row(store, CorrectionRequest, schedule._id(correction_id))
    if (
        row.target_table != "attendance_records"
        or row.initiator_id != actor.id
        or row.initiator_auth_version != actor.auth_version
    ):
        raise Forbidden()
    return row


def correction_review(correction_id):
    with transaction("academic_admin") as (store, actor):
        row = _owned_correction(store, actor, correction_id)
        if row.status == "pending" and sessions.now_utc() >= row.expires_at:
            raise Conflict(
                "This proposal expired. Prepare a new correction from the current record."
            )
        _read_audit(
            store,
            actor,
            "correction_requests",
            row.id,
            "Immutable attendance amendment reviewed",
        )
        return row


def apply_correction(correction_id, confirmed):
    if confirmed is not True:
        raise BadRequest("Confirm the exact proposed correction.")
    with transaction("academic_admin", step_up_action=CORRECTION_ACTION) as (
        store,
        actor,
    ):
        row = _owned_correction(store, actor, correction_id)
        if row.status == "applied":
            return store.get(AttendanceRecord, row.target_id).attendance_session_id
        if row.status != "pending" or sessions.now_utc() >= row.expires_at:
            raise Conflict("This correction is no longer pending or has expired.")
        base = _correction_base(store, row.target_id)
        academic.version_check(base.record, row.expected_record_version)
        academic.version_check(base.occurrence, row.expected_session_version)
        if base.current.correction_id != row.previous_correction_id or row.old_data != {
            "status": base.current.status,
            "remark": base.current.remark,
        }:
            raise Conflict(
                "This correction is stale. Review the newest attendance mark."
            )
        before = academic.snapshot(row)
        row.status, row.reviewer_id, row.reviewed_at = (
            "applied",
            actor.id,
            sessions.now_utc(),
        )
        store.flush()
        after = SimpleNamespace(**row.proposed_change, correction_id=row.id)
        _mark_audit(
            store, actor, base.record, "UPDATE", base.current, after, row.reason
        )
        academic.audit(
            store,
            actor,
            row,
            "UPDATE",
            before,
            "Attendance amendment applied; original mark retained",
        )
        return base.occurrence.id


def summary_scope(actor, student_id, term_id):
    if actor.role == "academic_admin":
        return academic.row_scope(
            actor, StudentProfile, student_id
        ) and academic.row_scope(actor, Term, term_id)
    if actor.role != "teacher" or any(
        type(v) is not int or not 0 < v < 2**63 for v in (student_id, term_id)
    ):
        return False
    with Session(db.engine) as store:
        return _summary_eligible(store, actor, student_id, term_id)


def _summary_eligible(store, actor, student_id, term_id):
    query = (
        select(Enrollment.id)
        .join(ClassSection, ClassSection.id == Enrollment.class_section_id)
        .where(Enrollment.student_id == student_id, ClassSection.term_id == term_id)
    )
    if actor.role == "teacher":
        query = (
            query.join(
                TeachingAssignment,
                TeachingAssignment.class_section_id == ClassSection.id,
            )
            .join(TeacherProfile, TeacherProfile.id == TeachingAssignment.teacher_id)
            .where(
                TeacherProfile.user_id == actor.id,
                TeacherProfile.is_active.is_(True),
                TeacherProfile.deleted_at.is_(None),
                TeachingAssignment.status == "active",
                TeachingAssignment.start_date < Enrollment.end_exclusive,
                TeachingAssignment.end_exclusive > Enrollment.start_date,
            )
        )
    return store.scalar(query.limit(1)) is not None


def calculate_student_attendance(student_id, term_id):
    """Academic overall/per-subject; teachers see only their dated assigned lessons."""
    schedule._id(student_id)
    schedule._id(term_id)
    with transaction("teacher", "academic_admin") as (store, actor):
        result = _calculate_student_attendance(store, actor, student_id, term_id)
        _read_audit(
            store,
            actor,
            "attendance_records",
            None,
            "Scoped finalized attendance summary calculated",
        )
        return result


def _calculate_student_attendance(store, actor, student_id, term_id, *, history=None):
    """Shared summary inside the caller's authorized, locked transaction."""
    if not _summary_eligible(store, actor, student_id, term_id):
        raise Forbidden()
    term = academic.get_row(store, Term, term_id)
    policy = _policy(store, term)
    student = academic.get_row(store, StudentProfile, student_id)
    query = (
        schedule._joined()
        .join(Enrollment, Enrollment.class_section_id == ClassSection.id)
        .where(
            Enrollment.student_id == student_id,
            Term.id == term_id,
            TimetableSlot.status == "active",
            TimetableSlot.start_date < Enrollment.end_exclusive,
            TimetableSlot.end_exclusive > Enrollment.start_date,
        )
        .add_columns(Enrollment)
    )
    if actor.role == "teacher":
        query = query.where(
            TeacherProfile.user_id == actor.id,
            TeacherProfile.is_active.is_(True),
            TeacherProfile.deleted_at.is_(None),
            TeachingAssignment.status == "active",
        )
    rows = store.execute(query.limit(1001)).all()
    if len(rows) > 1000:
        raise Conflict("This summary exceeds the term scheduling limit.")
    slots = [r[0].id for r in rows]
    occurrences = store.scalars(
        select(AttendanceSession).where(AttendanceSession.timetable_slot_id.in_(slots))
    ).all()
    occurrence_by_key = {(s.timetable_slot_id, s.local_date): s for s in occurrences}
    records = store.scalars(
        select(AttendanceRecord)
        .join(Enrollment, Enrollment.id == AttendanceRecord.enrollment_id)
        .where(
            AttendanceRecord.attendance_session_id.in_([s.id for s in occurrences]),
            Enrollment.student_id == student_id,
        )
    ).all()
    mark_by_key = {(r.attendance_session_id, r.enrollment_id): r for r in records}
    effective = _effective(store, records)
    groups = {}
    now = sessions.now_utc()
    for (
        slot,
        assignment,
        section,
        subject,
        teacher,
        room,
        slot_term,
        enrollment,
    ) in rows:
        group = groups.setdefault(
            subject.id,
            {
                "code": subject.code,
                "name_kh": subject.name_kh,
                "name_en": subject.name_en,
                "present": 0,
                "late": 0,
                "absent": 0,
                "excused": 0,
                "missing_sessions": 0,
                "draft_sessions": 0,
                "cancelled_sessions": 0,
                "incomplete_sessions": 0,
            },
        )
        first = max(slot.start_date, enrollment.start_date, assignment.start_date)
        end = min(
            slot.end_exclusive,
            enrollment.end_exclusive,
            assignment.end_exclusive,
            academic.today() + timedelta(days=1),
        )
        day = first + timedelta(days=(slot.weekday - first.weekday()) % 7)
        while day < end:
            if datetime.combine(day, slot.end_time, tzinfo=ZONE) <= now:
                occurrence = occurrence_by_key.get((slot.id, day))
                if occurrence is None:
                    group["missing_sessions"] += 1
                elif occurrence.status == "cancelled":
                    group["cancelled_sessions"] += 1
                elif occurrence.status == "draft":
                    group["draft_sessions"] += 1
                else:
                    mark = mark_by_key.get((occurrence.id, enrollment.id))
                    if (
                        occurrence.grading_policy_id != policy.id
                        or mark is None
                        or effective[mark.id].status == "unmarked"
                    ):
                        group["incomplete_sessions"] += 1
                    else:
                        value = effective[mark.id]
                        group[value.status] += 1
                        if history is not None and value.status in {
                            "absent",
                            "late",
                            "excused",
                        }:
                            history.append(
                                (day, subject.name_kh, value.status, value.remark or "")
                            )
            day += timedelta(days=7)
    totals = {
        k: sum(g[k] for g in groups.values())
        for k in (
            "present",
            "late",
            "absent",
            "excused",
            "missing_sessions",
            "draft_sessions",
            "cancelled_sessions",
            "incomplete_sessions",
        )
    }

    def finish(group):
        denominator = (
            group["present"]
            + group["late"]
            + group["absent"]
            + (group["excused"] if policy.attendance_rules["include_excused"] else 0)
        )
        raw = (
            Decimal(group["present"] + group["late"]) * 100 / denominator
            if denominator
            else None
        )
        return dict(
            group,
            denominator=denominator,
            rate=raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if raw is not None
            else None,
            below_threshold=raw is not None
            and raw < policy.attendance_warning_threshold,
        )

    return {
        "student_code": student.student_code,
        "name_kh": student.full_name_kh,
        "term": term,
        "policy": policy,
        "subjects": [finish(g) for g in groups.values()],
        "overall": finish(totals),
        "teacher_scope": actor.role == "teacher",
    }
