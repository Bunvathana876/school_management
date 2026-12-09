"""Dated timetable validation, atomic future revisions and academic-only views."""

import csv
import io
from datetime import date, time, timedelta
from types import SimpleNamespace

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from werkzeug.exceptions import BadRequest, Conflict, NotFound

from app.extensions import db
from app.models import (
    AttendanceSession,
    Classroom,
    ClassSection,
    Curriculum,
    CurriculumSubject,
    GradeLevel,
    Subject,
    TeacherProfile,
    TeachingAssignment,
    Term,
    TimetableSlot,
    User,
)
from app.services import academic_service as academic
from app.services.audit_service import log_audit
from app.services.import_service import safe_csv_cell
from app.services.rules import shared_weekday

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MAX_WEEK_SLOTS = 500


def _id(value):
    if type(value) is not int or not 0 < value < 2**63:
        raise BadRequest("Choose a valid school record.")
    return value


def _dates(first, end):
    if type(first) is not date or type(end) is not date or first >= end:
        raise BadRequest("Choose a valid, nonempty effective date interval.")


def _teacher(store, teacher_id):
    teacher = academic.get_row(store, TeacherProfile, _id(teacher_id))
    user = store.get(User, teacher.user_id) if teacher.user_id else None
    if (
        not academic.active(teacher)
        or user
        and (not academic.active(user) or user.role != "teacher")
    ):
        raise Conflict(
            "Choose an active teacher profile with a compatible active account, if linked."
        )
    return teacher


def _section(store, section_id):
    section = academic.get_row(store, ClassSection, _id(section_id))
    term = academic.editable_term(store, section.term_id)
    curriculum = store.get(Curriculum, section.curriculum_id)
    if (
        section.status != "active"
        or term.program_type != "k12_khmer"
        or not academic.active(curriculum)
        or not academic.active(store.get(GradeLevel, curriculum.grade_level_id))
    ):
        raise Conflict(
            "Choose an active K–12 class in an editable term and curriculum."
        )
    return section, term


def _offering(store, section, subject_id):
    subject = academic.get_row(store, Subject, _id(subject_id))
    offering = store.scalar(
        select(CurriculumSubject).where(
            CurriculumSubject.curriculum_id == section.curriculum_id,
            CurriculumSubject.subject_id == subject.id,
        )
    )
    if offering is None or not academic.active(subject):
        raise Conflict("The active subject must belong to this class curriculum.")
    return offering, subject


def _joined():
    return (
        select(
            TimetableSlot,
            TeachingAssignment,
            ClassSection,
            Subject,
            TeacherProfile,
            Classroom,
            Term,
        )
        .join(
            TeachingAssignment,
            TeachingAssignment.id == TimetableSlot.teaching_assignment_id,
        )
        .join(ClassSection, ClassSection.id == TeachingAssignment.class_section_id)
        .join(
            CurriculumSubject,
            CurriculumSubject.id == TeachingAssignment.curriculum_subject_id,
        )
        .join(Subject, Subject.id == CurriculumSubject.subject_id)
        .join(TeacherProfile, TeacherProfile.id == TeachingAssignment.teacher_id)
        .join(Classroom, Classroom.id == TimetableSlot.classroom_id)
        .join(Term, Term.id == ClassSection.term_id)
    )


def _inspect_slot(
    store,
    term_id,
    class_section_id,
    subject_id,
    teacher_id,
    classroom_id,
    day_of_week,
    start_time,
    end_time,
    exclude_slot_id=None,
    *,
    start_date=None,
    end_exclusive=None,
):
    _id(term_id)
    section, term = _section(store, class_section_id)
    if section.term_id != term_id:
        raise Conflict("The selected class does not belong to this term.")
    teacher = _teacher(store, teacher_id)
    offering, subject = _offering(store, section, subject_id)
    room = academic.get_row(store, Classroom, _id(classroom_id))
    if not academic.active(room) or room.capacity < section.max_students:
        raise Conflict(
            "Choose an active classroom large enough for the class maximum size."
        )
    if type(day_of_week) is not int or not 0 <= day_of_week <= 6:
        raise BadRequest("Weekday must be Monday (0) through Sunday (6).")
    if (
        any(type(t) is not time or t.tzinfo is not None for t in (start_time, end_time))
        or start_time >= end_time
    ):
        raise BadRequest(
            "Start time must be before end time, using same-day Phnom Penh local times."
        )
    query = select(TeachingAssignment).where(
        TeachingAssignment.teacher_id == teacher.id,
        TeachingAssignment.class_section_id == section.id,
        TeachingAssignment.curriculum_subject_id == offering.id,
        TeachingAssignment.status == "active",
    )
    if start_date is not None or end_exclusive is not None:
        _dates(start_date, end_exclusive)
        query = query.where(
            TeachingAssignment.start_date <= start_date,
            TeachingAssignment.end_exclusive >= end_exclusive,
        )
    matches = store.scalars(query.limit(2)).all()
    if len(matches) != 1:
        raise Conflict(
            "Choose an existing active teaching assignment covering the whole date interval. Supply dates if assignments differ by period."
        )
    assignment = matches[0]
    first, end = (
        start_date or assignment.start_date,
        end_exclusive or assignment.end_exclusive,
    )
    if not term.start_date <= first < end <= term.end_exclusive:
        raise Conflict(
            "Effective dates must be within the term and teaching assignment."
        )
    if not shared_weekday(first, end, first, end, day_of_week):
        raise Conflict("The effective interval contains no occurrence of this weekday.")
    if exclude_slot_id is not None:
        old = academic.get_row(store, TimetableSlot, _id(exclude_slot_id))
        if old.teaching_assignment_id != assignment.id:
            raise Conflict(
                "An edit must retain its teaching assignment; use separately reviewed dated assignments for teacher changes."
            )
    # Deliberately no term filter: a teacher or room is shared across calendars.
    candidates = store.execute(
        _joined()
        .where(
            TimetableSlot.id != (exclude_slot_id or 0),
            TimetableSlot.status == "active",
            TimetableSlot.weekday == day_of_week,
            TimetableSlot.start_time < end_time,
            TimetableSlot.end_time > start_time,
            TimetableSlot.start_date < end,
            TimetableSlot.end_exclusive > first,
            or_(
                TeachingAssignment.teacher_id == teacher.id,
                ClassSection.id == section.id,
                Classroom.id == room.id,
            ),
        )
        .order_by(TimetableSlot.start_date, TimetableSlot.start_time, TimetableSlot.id)
        .limit(101)
    ).all()
    messages = []
    for (
        slot,
        other_assignment,
        other_class,
        other_subject,
        other_teacher,
        other_room,
        other_term,
    ) in candidates:
        if not shared_weekday(
            first, end, slot.start_date, slot.end_exclusive, day_of_week
        ):
            continue
        types = []
        if other_assignment.teacher_id == teacher.id:
            types.append("Teacher conflict")
        if other_room.id == room.id:
            types.append("Classroom conflict")
        if other_class.id == section.id:
            types.append("Class section conflict")
        begins = max(first, slot.start_date)
        occurrence = begins + timedelta(days=(day_of_week - begins.weekday()) % 7)
        messages.append(
            f"{', '.join(types)}: {other_class.code} ({other_class.name_kh or other_class.code}) · "
            f"{other_subject.code} / {other_subject.name_en} · {other_teacher.teacher_code} · room {other_room.room_code} · "
            f"{DAYS[day_of_week]} {slot.start_time:%H:%M}–{slot.end_time:%H:%M}, starting {occurrence.isoformat()} "
            f"in term {other_term.code} (slot #{slot.id})."
        )
    if len(candidates) == 101:
        # Never announce availability after truncating a candidate search.
        messages.append(
            "Too many overlapping schedule records to validate. Narrow the effective dates."
        )
    return SimpleNamespace(
        assignment=assignment,
        section=section,
        term=term,
        room=room,
        subject=subject,
        teacher=teacher,
        first=first,
        end=end,
        messages=messages,
    )


def validate_timetable_slot(
    term_id,
    class_section_id,
    subject_id,
    teacher_id,
    classroom_id,
    day_of_week,
    start_time,
    end_time,
    exclude_slot_id=None,
    *,
    start_date=None,
    end_exclusive=None,
):
    """Authorized advisory check; [] means valid now, never a seat/resource reservation.

    teacher_id is a TeacherProfile ID; subject_id is a Subject ID. Optional dates
    default only when one active assignment unambiguously supplies the range.
    Mutations use the same inspector again inside their authorized transaction.
    """
    with academic.transaction() as (store, _):
        try:
            return _inspect_slot(
                store,
                term_id,
                class_section_id,
                subject_id,
                teacher_id,
                classroom_id,
                day_of_week,
                start_time,
                end_time,
                exclude_slot_id,
                start_date=start_date,
                end_exclusive=end_exclusive,
            ).messages
        except (BadRequest, Conflict, NotFound) as exc:
            return [exc.description]


def create_assignment(section_id, subject_id, teacher_id, first, end, confirmed):
    if confirmed is not True:
        raise BadRequest("Confirm the dated teaching responsibility.")
    _dates(first, end)
    with academic.transaction() as (store, actor):
        section, term = _section(store, section_id)
        teacher = _teacher(store, teacher_id)
        offering, _ = _offering(store, section, subject_id)
        if (
            not term.start_date <= first < end <= term.end_exclusive
            or first <= academic.today()
        ):
            raise Conflict(
                "New teaching assignments must start after today and stay within the term."
            )
        if store.scalar(
            select(TeachingAssignment.id)
            .where(
                TeachingAssignment.class_section_id == section.id,
                TeachingAssignment.curriculum_subject_id == offering.id,
                TeachingAssignment.start_date < end,
                TeachingAssignment.end_exclusive > first,
            )
            .limit(1)
        ):
            raise Conflict(
                "This class subject already has a primary teacher during these dates, including historical assignments."
            )
        row = TeachingAssignment(
            teacher_id=teacher.id,
            class_section_id=section.id,
            curriculum_subject_id=offering.id,
            start_date=first,
            end_exclusive=end,
        )
        store.add(row)
        store.flush()
        academic.audit(
            store,
            actor,
            row,
            "CREATE",
            reason="Dated teaching responsibility explicitly assigned",
        )
        return row.id


def slot_scope(actor, slot_id):
    if (
        actor.role != "academic_admin"
        or type(slot_id) is not int
        or not 0 < slot_id < 2**63
    ):
        return False
    with Session(db.engine) as store:
        return store.get(TimetableSlot, slot_id) is not None


def editor_scope(actor, slot_id=None):
    return (
        actor.role == "academic_admin"
        if slot_id is None
        else slot_scope(actor, slot_id)
    )


def _old_slot(store, slot_id, expected_version):
    old = academic.get_row(store, TimetableSlot, _id(slot_id))
    academic.version_check(old, expected_version)
    assignment = store.get(TeachingAssignment, old.teaching_assignment_id)
    _section(store, assignment.class_section_id)
    if (
        old.status != "active"
        or assignment.status != "active"
        or store.scalar(
            select(TimetableSlot.id)
            .where(TimetableSlot.replaces_slot_id == old.id)
            .limit(1)
        )
    ):
        raise Conflict(
            "This slot was ended or revised. Open the current version before changing it."
        )
    return old


def _future_cut(store, old, effective_date):
    if (
        type(effective_date) is not date
        or not old.start_date <= effective_date < old.end_exclusive
        or effective_date <= academic.today()
    ):
        raise Conflict(
            "Choose a date inside this slot interval, after today in Phnom Penh."
        )
    if store.scalar(
        select(AttendanceSession.id)
        .where(
            AttendanceSession.timetable_slot_id == old.id,
            AttendanceSession.local_date >= effective_date,
        )
        .limit(1)
    ):
        raise Conflict(
            "The change would remove recorded attendance. A separately reviewed correction is required."
        )


def _prepare(store, values, slot_id=None):
    assignment = academic.get_row(
        store, TeachingAssignment, _id(values["assignment_id"])
    )
    section = academic.get_row(store, ClassSection, assignment.class_section_id)
    offering = store.get(CurriculumSubject, assignment.curriculum_subject_id)
    first, end = values["first"], values["end"]
    if type(first) is not date or first <= academic.today():
        raise Conflict("New or revised lessons must begin after today in Phnom Penh.")
    old = None
    if slot_id is not None:
        old = _old_slot(store, slot_id, values["expected_version"])
        _future_cut(store, old, first)
        if assignment.id != old.teaching_assignment_id or end != old.end_exclusive:
            raise Conflict(
                "A revision retains the teaching assignment and final date; choose a future change date."
            )
    result = _inspect_slot(
        store,
        section.term_id,
        section.id,
        offering.subject_id,
        assignment.teacher_id,
        values["classroom_id"],
        values["weekday"],
        values["start_time"],
        values["end_time"],
        slot_id,
        start_date=first,
        end_exclusive=end,
    )
    return result, old


def check_slot(values, slot_id=None):
    with academic.transaction() as (store, _):
        result, _ = _prepare(store, values, slot_id)
        return result.messages


def save_slot(values, slot_id=None):
    with academic.transaction() as (store, actor):
        result, old = _prepare(store, values, slot_id)
        if result.messages:
            raise Conflict("\n".join(result.messages))
        if old is not None:
            _close(
                store,
                actor,
                old,
                result.first,
                "Future lessons replaced by a linked slot revision",
            )
        row = TimetableSlot(
            teaching_assignment_id=result.assignment.id,
            classroom_id=result.room.id,
            weekday=values["weekday"],
            start_time=values["start_time"],
            end_time=values["end_time"],
            start_date=result.first,
            end_exclusive=result.end,
            replaces_slot_id=old.id if old else None,
        )
        store.add(row)
        store.flush()
        academic.audit(
            store,
            actor,
            row,
            "CREATE",
            reason="Recurring timetable slot created"
            if old is None
            else "Linked future timetable revision created",
        )
        return row.id, result.section.id


def _close(store, actor, old, effective_date, reason):
    before = academic.snapshot(old)
    if effective_date == old.start_date:
        old.status = "retired"
    else:
        old.end_exclusive = effective_date
    store.flush()
    academic.audit(store, actor, old, "UPDATE", before, reason)


def end_slot(slot_id, expected_version, effective_date, confirmed):
    if confirmed is not True:
        raise BadRequest("Confirm ending future lessons.")
    with academic.transaction() as (store, actor):
        old = _old_slot(store, slot_id, expected_version)
        _future_cut(store, old, effective_date)
        _close(
            store,
            actor,
            old,
            effective_date,
            "Future recurring lessons ended; prior occurrences preserved",
        )
        return store.get(
            TeachingAssignment, old.teaching_assignment_id
        ).class_section_id


def editor_context(slot_id=None):
    with academic.transaction() as (store, actor):
        data = {
            "class_section_id": [
                (r.id, f"{r.code} · {r.name_kh} (term #{r.term_id})")
                for r in store.scalars(
                    select(ClassSection).order_by(ClassSection.id).limit(1000)
                )
            ],
            "teacher_id": [
                (r.id, f"{r.teacher_code} · {r.full_name_kh}")
                for r in store.scalars(
                    select(TeacherProfile)
                    .order_by(TeacherProfile.teacher_code)
                    .limit(1000)
                )
            ],
            "subject_id": [
                (r.id, f"{r.code} · {r.name_kh} / {r.name_en}")
                for r in store.scalars(
                    select(Subject).order_by(Subject.code).limit(1000)
                )
            ],
            "classroom_id": [
                (r.id, f"{r.room_code} · {r.label} ({r.capacity} seats)")
                for r in store.scalars(
                    select(Classroom).order_by(Classroom.room_code).limit(1000)
                )
            ],
        }
        assignments = store.execute(
            select(TeachingAssignment, ClassSection, Subject, TeacherProfile)
            .join(ClassSection, ClassSection.id == TeachingAssignment.class_section_id)
            .join(
                CurriculumSubject,
                CurriculumSubject.id == TeachingAssignment.curriculum_subject_id,
            )
            .join(Subject, Subject.id == CurriculumSubject.subject_id)
            .join(TeacherProfile, TeacherProfile.id == TeachingAssignment.teacher_id)
            .order_by(TeachingAssignment.id.desc())
            .limit(1000)
        ).all()
        data["assignment_id"] = [
            (
                a.id,
                f"{c.code} · {s.code} · {t.teacher_code} · {a.start_date}–{a.end_exclusive - timedelta(days=1)} · {a.status}",
            )
            for a, c, s, t in assignments
        ]
        old = academic.get_row(store, TimetableSlot, _id(slot_id)) if slot_id else None
        log_audit(
            actor.id,
            "READ",
            "timetable_slots",
            slot_id,
            session=store,
            reason="Timetable builder metadata viewed",
        )
        return data, old


def list_assignments(page=1):
    if type(page) is not int or not 1 <= page <= 100000:
        raise BadRequest("Invalid page.")
    with academic.transaction() as (store, actor):
        query = (
            select(TeachingAssignment, ClassSection, Subject, TeacherProfile)
            .join(ClassSection, ClassSection.id == TeachingAssignment.class_section_id)
            .join(
                CurriculumSubject,
                CurriculumSubject.id == TeachingAssignment.curriculum_subject_id,
            )
            .join(Subject, Subject.id == CurriculumSubject.subject_id)
            .join(TeacherProfile, TeacherProfile.id == TeachingAssignment.teacher_id)
        )
        count = store.scalar(select(func.count()).select_from(query.subquery()))
        rows = store.execute(
            query.order_by(TeachingAssignment.id.desc())
            .offset((page - 1) * 25)
            .limit(25)
        ).all()
        log_audit(
            actor.id,
            "READ",
            "teaching_assignments",
            None,
            session=store,
            reason="Dated teaching assignment directory viewed",
        )
        return rows, count


def week_start(day):
    if type(day) is not date:
        raise BadRequest("Choose a valid week date.")
    try:
        monday = day - timedelta(days=day.weekday())
        monday + timedelta(days=7)
        return monday
    except OverflowError:
        raise BadRequest("Choose a week inside the supported calendar.") from None


def weekly(scope, ref_id, day, *, output="view"):
    if scope not in {"class", "teacher"} or output not in {"view", "print", "csv"}:
        raise BadRequest("Choose a class or teacher timetable.")
    first = week_start(day)
    with academic.transaction() as (store, actor):
        model = ClassSection if scope == "class" else TeacherProfile
        resource = academic.get_row(store, model, _id(ref_id))
        query = _joined().where(
            TimetableSlot.status == "active",
            TimetableSlot.start_date < first + timedelta(days=7),
            TimetableSlot.end_exclusive > first,
            ClassSection.id == ref_id
            if scope == "class"
            else TeacherProfile.id == ref_id,
        )
        rows = store.execute(
            query.order_by(
                TimetableSlot.start_time, TimetableSlot.end_time, TimetableSlot.id
            ).limit(MAX_WEEK_SLOTS + 1)
        ).all()
        if len(rows) > MAX_WEEK_SLOTS:
            raise Conflict("This timetable exceeds the weekly display/export limit.")
        current_ids = [r[0].id for r in rows]
        revised = set(
            store.scalars(
                select(TimetableSlot.replaces_slot_id).where(
                    TimetableSlot.replaces_slot_id.in_(current_ids)
                )
            )
        )
        days = [
            {"name": name, "date": first + timedelta(days=i), "lessons": []}
            for i, name in enumerate(DAYS)
        ]
        for slot, assignment, section, subject, teacher, room, term in rows:
            local_date = days[slot.weekday]["date"]
            if slot.start_date <= local_date < slot.end_exclusive:
                days[slot.weekday]["lessons"].append(
                    SimpleNamespace(
                        slot=slot,
                        assignment=assignment,
                        section=section,
                        subject=subject,
                        teacher=teacher,
                        room=room,
                        term=term,
                        date=local_date,
                        editable=slot.id not in revised
                        and slot.end_exclusive > academic.today() + timedelta(days=1)
                        and term.status in {"setup", "open"}
                        and assignment.status == "active",
                    )
                )
        title = (
            f"{resource.code} · {resource.name_kh}"
            if scope == "class"
            else f"{resource.teacher_code} · {resource.full_name_kh}"
        )
        log_audit(
            actor.id,
            "READ",
            "timetable_slots",
            None,
            session=store,
            reason={
                "view": "Weekly timetable viewed",
                "print": "Weekly timetable print view generated for release",
                "csv": "Weekly timetable CSV generated for release",
            }[output],
        )
        if output == "csv":
            stream = io.StringIO(newline="")
            writer = csv.writer(stream)
            writer.writerow(
                (
                    "date",
                    "weekday",
                    "start_time",
                    "end_time",
                    "class_code",
                    "class_name_kh",
                    "subject_code",
                    "subject_name_kh",
                    "subject_name_en",
                    "teacher_code",
                    "teacher_name_kh",
                    "room_code",
                    "term_code",
                )
            )
            for day_row in days:
                for r in day_row["lessons"]:
                    writer.writerow(
                        [
                            safe_csv_cell(v)
                            for v in (
                                r.date,
                                day_row["name"],
                                r.slot.start_time,
                                r.slot.end_time,
                                r.section.code,
                                r.section.name_kh,
                                r.subject.code,
                                r.subject.name_kh,
                                r.subject.name_en,
                                r.teacher.teacher_code,
                                r.teacher.full_name_kh,
                                r.room.room_code,
                                r.term.code,
                            )
                        ]
                    )
            return stream.getvalue().encode("utf-8-sig")
        return {
            "title": title,
            "days": days,
            "week": first,
            "scope": scope,
            "ref_id": ref_id,
        }
