"""Immutable attendance amendment proposals, review, and confirmation."""

from datetime import timedelta
from types import SimpleNamespace

from sqlalchemy import func, select
from werkzeug.exceptions import BadRequest, Conflict, Forbidden

from app.models import (
    AttendanceRecord,
    AttendanceSession,
    ClassSection,
    CorrectionRequest,
    Enrollment,
    StudentProfile,
    TeachingAssignment,
    Term,
    TimetableSlot,
)
from app.security import sessions
from app.services import academic_service as academic
from app.services import schedule_service as schedule
from app.services.attendance_service.common import (
    CORRECTION_ACTION,
    MARKS,
    _effective,
    _policy,
    _read_audit,
    _text,
    transaction,
)
from app.services.attendance_service.sessions import _mark_audit
from app.services.attendance_service.common import log_audit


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
