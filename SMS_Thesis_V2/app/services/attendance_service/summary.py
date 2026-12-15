"""Scoped student attendance rate and threshold summaries."""

import csv
import io
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session
from werkzeug.exceptions import Conflict, Forbidden

from app.extensions import db
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    ClassSection,
    Enrollment,
    StudentProfile,
    TeacherProfile,
    TeachingAssignment,
    Term,
    TimetableSlot,
)
from app.security import policies, sessions
from app.services import academic_service as academic
from app.services import schedule_service as schedule
from app.services.import_service import safe_csv_cell
from app.services.attendance_service.common import (
    ZONE,
    _effective,
    _policy,
    _read_audit,
    transaction,
)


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


def export_student_attendance_csv(result):
    """Render an authorized student attendance summary as UTF-8 BOM CSV."""
    stream = io.StringIO(newline="")
    stream.write("\ufeff")
    writer = csv.writer(stream)
    writer.writerow(
        (
            "student_code",
            "student_name_kh",
            "term_code",
            "scope",
            "subject_name_kh",
            "present",
            "late",
            "absent",
            "excused",
            "denominator",
            "rate_percent",
            "below_threshold",
        )
    )
    term_code = getattr(result["term"], "code", "")
    for subject in result["subjects"]:
        writer.writerow(
            [
                safe_csv_cell(v)
                for v in (
                    result["student_code"],
                    result["name_kh"],
                    term_code,
                    "subject",
                    subject.get("subject_kh", ""),
                    subject["present"],
                    subject["late"],
                    subject["absent"],
                    subject["excused"],
                    subject["denominator"],
                    "" if subject["rate"] is None else str(subject["rate"]),
                    "yes" if subject["below_threshold"] else "no",
                )
            ]
        )
    overall = result["overall"]
    writer.writerow(
        [
            safe_csv_cell(v)
            for v in (
                result["student_code"],
                result["name_kh"],
                term_code,
                "overall",
                "ALL",
                overall["present"],
                overall["late"],
                overall["absent"],
                overall["excused"],
                overall["denominator"],
                "" if overall["rate"] is None else str(overall["rate"]),
                "yes" if overall["below_threshold"] else "no",
            )
        ]
    )
    return stream.getvalue()
