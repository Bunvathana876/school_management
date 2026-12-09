"""Dated K–12 placement transactions; historical segments count toward capacity."""

from datetime import date

from sqlalchemy import func, select
from werkzeug.exceptions import BadRequest, Conflict

from app.models import (
    Classroom,
    ClassSection,
    Curriculum,
    Enrollment,
    GradeLevel,
    StudentProfile,
    Term,
)
from app.services.academic_service import (
    active,
    audit,
    editable_term,
    get_row,
    snapshot,
    transaction,
    version_check,
)
from app.services.audit_service import log_audit


def eligible_section(store, section_id):
    section = get_row(store, ClassSection, section_id)
    term = editable_term(store, section.term_id)
    curriculum = get_row(store, Curriculum, section.curriculum_id)
    if (
        section.status != "active"
        or term.program_type != "k12_khmer"
        or not active(curriculum)
        or not active(get_row(store, GradeLevel, curriculum.grade_level_id))
    ):
        raise Conflict("Choose an active K–12 class and curriculum.")
    capacity = section.max_students
    if section.default_room_id:
        room = get_row(store, Classroom, section.default_room_id)
        if not active(room):
            raise Conflict("The default classroom is inactive.")
        capacity = min(capacity, room.capacity)
    return section, term, capacity


def validate_placement(store, student_id, section_id, first, end, exclude_id=None):
    if type(first) is not date or type(end) is not date or first >= end:
        raise BadRequest("Invalid enrollment dates.")
    section, term, capacity = eligible_section(store, section_id)
    student = get_row(store, StudentProfile, student_id)
    if not active(student) or student.status != "active":
        raise Conflict("The student profile is not active.")
    if not term.start_date <= first < end <= term.end_exclusive:
        raise Conflict("Enrollment dates must be within the term.")
    if store.scalar(
        select(Enrollment.id)
        .where(
            Enrollment.student_id == student_id,
            Enrollment.id != (exclude_id or 0),
            Enrollment.start_date < end,
            Enrollment.end_exclusive > first,
        )
        .limit(1)
    ):
        raise Conflict("This student already has a K–12 placement during these dates.")
    # Sweep all intersecting segments, regardless of present-day status. End and
    # start on the same date cancel: intervals are [start, end), not timestamps.
    events = {first: 0}
    for start, stop in store.execute(
        select(Enrollment.start_date, Enrollment.end_exclusive).where(
            Enrollment.class_section_id == section.id,
            Enrollment.id != (exclude_id or 0),
            Enrollment.start_date < end,
            Enrollment.end_exclusive > first,
        )
    ):
        begin, finish = max(first, start), min(end, stop)
        events[begin] = events.get(begin, 0) + 1
        events[finish] = events.get(finish, 0) - 1
    count = 0
    for day, delta in sorted(events.items()):
        count += delta
        if day < end and count >= capacity:
            raise Conflict(
                "The destination class or room is full during the requested dates."
            )
    return section


def enroll(student_id, section_id, first, end):
    with transaction() as (store, actor):
        validate_placement(store, student_id, section_id, first, end)
        row = Enrollment(
            student_id=student_id,
            class_section_id=section_id,
            start_date=first,
            end_exclusive=end,
            reason="Verified school registration",
            created_by=actor.id,
        )
        store.add(row)
        store.flush()
        audit(
            store,
            actor,
            row,
            "CREATE",
            reason="Student enrolled in dated class segment",
        )
        return row.id


def transfer(enrollment_id, destination_id, effective_date, expected_version):
    with transaction() as (store, actor):
        old = get_row(store, Enrollment, enrollment_id)
        version_check(old, expected_version)
        source, _, _ = eligible_section(store, old.class_section_id)
        destination, _, _ = eligible_section(store, destination_id)
        if (
            old.status != "active"
            or source.id == destination.id
            or source.term_id != destination.term_id
            or source.curriculum_id != destination.curriculum_id
        ):
            raise Conflict(
                "Transfers require an active placement and a different class in the same term and curriculum."
            )
        if (
            type(effective_date) is not date
            or not old.start_date < effective_date < old.end_exclusive
        ):
            raise Conflict(
                "Transfer date must be inside the existing placement, after its first date."
            )
        end = old.end_exclusive
        validate_placement(
            store,
            old.student_id,
            destination.id,
            effective_date,
            end,
            exclude_id=old.id,
        )
        before = snapshot(old)
        old.status = "transferred"
        old.end_exclusive = effective_date
        # Existing PostgreSQL guard refuses any attendance/score whose eligibility
        # would be invalidated, including drafts. Failure rolls back both rows.
        store.flush()
        new = Enrollment(
            student_id=old.student_id,
            class_section_id=destination.id,
            start_date=effective_date,
            end_exclusive=end,
            reason="Approved same-curriculum transfer",
            created_by=actor.id,
        )
        store.add(new)
        store.flush()
        audit(store, actor, old, "UPDATE", before, "Transfer closed previous placement")
        audit(
            store, actor, new, "CREATE", reason="Transfer created destination placement"
        )
        return new.id


def roster(section_id, page=1):
    if not 1 <= page <= 100000:
        raise BadRequest()
    with transaction() as (store, actor):
        section = get_row(store, ClassSection, section_id)
        term = get_row(store, Term, section.term_id)
        query = (
            select(Enrollment, StudentProfile.student_code, StudentProfile.full_name_kh)
            .join(StudentProfile, StudentProfile.id == Enrollment.student_id)
            .where(Enrollment.class_section_id == section.id)
        )
        total = store.scalar(select(func.count()).select_from(query.subquery()))
        rows = store.execute(
            query.order_by(Enrollment.start_date, Enrollment.id)
            .offset((page - 1) * 25)
            .limit(25)
        ).all()
        log_audit(
            actor.id,
            "READ",
            "enrollments",
            None,
            session=store,
            reason="Dated class roster viewed",
        )
        return section, term, rows, total


def transfer_context(enrollment_id):
    with transaction() as (store, _):
        old = get_row(store, Enrollment, enrollment_id)
        source = get_row(store, ClassSection, old.class_section_id)
        student = get_row(store, StudentProfile, old.student_id)
        destinations = store.scalars(
            select(ClassSection)
            .where(
                ClassSection.id != source.id,
                ClassSection.term_id == source.term_id,
                ClassSection.curriculum_id == source.curriculum_id,
                ClassSection.status == "active",
            )
            .order_by(ClassSection.id)
            .limit(1000)
        ).all()
        return (
            old,
            source,
            student,
            [(r.id, f"{r.code} · {r.name_kh or r.code}") for r in destinations],
        )
