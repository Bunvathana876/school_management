"""Shared constants, scopes, roster helpers, and audit utilities for attendance."""

import unicodedata
from datetime import date, datetime, timezone
from types import SimpleNamespace

from flask import request
from sqlalchemy import select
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
import sys
from app.services.audit_service import log_audit as _default_log_audit


def log_audit(*args, **kwargs):
    pkg = sys.modules.get('app.services.attendance_service')
    fn = getattr(pkg, 'log_audit', _default_log_audit) if pkg else _default_log_audit
    return fn(*args, **kwargs)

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
