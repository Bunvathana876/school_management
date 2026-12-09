"""Database-scoped ABAC. Call after session/RBAC; recheck in the write transaction.

The compact teacher mutation helpers fail closed without date/resource context.
Read-only ownership probes must explicitly request action="view".
No policy grants a teacher an entire profile/report through roster membership.
"""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import exists, select

from app.extensions import db
from app.models import (
    Assessment,
    AttendanceSession,
    ClassSection,
    CurriculumSubject,
    Enrollment,
    Gradebook,
    GradingPolicy,
    GuardianLink,
    GuardianProfile,
    PolicySubject,
    ResultPublication,
    StudentProfile,
    StudentScore,
    TeacherProfile,
    TeachingAssignment,
    Term,
    TermResult,
    TimetableSlot,
    User,
)

BUSINESS_ZONE = ZoneInfo("Asia/Phnom_Penh")
PROFILE_FIELDS = frozenset(
    {
        "student_code",
        "full_name_kh",
        "full_name_en",
        "gender",
        "date_of_birth",
        "status",
    }
)
ROSTER_FIELDS = frozenset({"student_code", "full_name_kh", "full_name_en"})


def _id(value):
    # Do not accept booleans, huge IDs, user-controlled ORM attributes or SQL.
    if hasattr(value, "id"):
        value = value.id
    return value if type(value) is int and 0 < value < 2**63 else None


def _actor(user, store):
    user_id = _id(user)
    if user_id is None:
        return None
    # Re-read current role/state even when the caller's ORM instance is stale.
    with store.no_autoflush:
        return store.scalar(
            select(User)
            .where(
                User.id == user_id, User.is_active.is_(True), User.deleted_at.is_(None)
            )
            .execution_options(populate_existing=True)
        )


def _today(now=None):
    moment = now or datetime.now(timezone.utc)
    if not isinstance(moment, datetime) or moment.utcoffset() is None:
        raise ValueError("Policy clock must be timezone-aware")
    return moment.astimezone(BUSINESS_ZONE).date()


def _teacher_assignments(actor, when):
    return (
        select(TeachingAssignment)
        .join(TeacherProfile, TeacherProfile.id == TeachingAssignment.teacher_id)
        .join(ClassSection, ClassSection.id == TeachingAssignment.class_section_id)
        .join(Term, Term.id == ClassSection.term_id)
        .join(
            CurriculumSubject,
            CurriculumSubject.id == TeachingAssignment.curriculum_subject_id,
        )
        .where(
            TeacherProfile.user_id == actor.id,
            TeacherProfile.is_active.is_(True),
            TeacherProfile.deleted_at.is_(None),
            TeachingAssignment.status == "active",
            TeachingAssignment.start_date <= when,
            TeachingAssignment.end_exclusive > when,
            ClassSection.status == "active",
            Term.start_date <= when,
            Term.end_exclusive > when,
            CurriculumSubject.curriculum_id == ClassSection.curriculum_id,
        )
    )


def student_scope(user, *, resource="profile", business_date=None, session=None):
    """Scoped, projected SELECT. Consume with execute(...).mappings(), never ORM dumps."""
    store = session if session is not None else db.session
    actor = _actor(user, store)
    fields = (
        ROSTER_FIELDS
        if (actor is not None and actor.role == "teacher")
        or resource in {"roster", "schedule"}
        else PROFILE_FIELDS
    )
    query = select(
        StudentProfile.id, *(getattr(StudentProfile, name) for name in sorted(fields))
    ).where(StudentProfile.is_active.is_(True), StudentProfile.deleted_at.is_(None))
    # A profile identifier cannot establish a publication or finalized-summary
    # state, even for an administrator. Those policies need the actual resource.
    if actor is None or resource not in {"profile", "roster", "schedule"}:
        return query.where(False)
    if actor.role == "academic_admin":
        return query
    if actor.role == "super_admin":
        return query.where(False)
    if actor.role == "student":
        return query.where(StudentProfile.user_id == actor.id)
    if actor.role == "parent":
        verified = (
            select(GuardianLink.id)
            .join(GuardianProfile, GuardianProfile.id == GuardianLink.guardian_id)
            .where(
                GuardianLink.student_id == StudentProfile.id,
                GuardianLink.status == "active",
                GuardianLink.verified_by.is_not(None),
                GuardianLink.verified_at.is_not(None),
                GuardianLink.revoked_at.is_(None),
                GuardianProfile.user_id == actor.id,
                GuardianProfile.is_active.is_(True),
                GuardianProfile.deleted_at.is_(None),
            )
        )
        return query.where(exists(verified))
    if actor.role == "teacher" and resource in {"roster", "schedule"}:
        when = business_date or _today()
        if type(when) is not date:
            return query.where(False)
        assignments = _teacher_assignments(actor, when).with_only_columns(
            TeachingAssignment.class_section_id
        )
        placement = select(Enrollment.id).where(
            Enrollment.student_id == StudentProfile.id,
            Enrollment.start_date <= when,
            Enrollment.end_exclusive > when,
            Enrollment.class_section_id.in_(assignments),
        )
        # An assignment establishes roster authority; a timetable occurrence is
        # additionally required for attendance mutation in the slot policy.
        return query.where(exists(placement))
    return query.where(False)


def can_user_view_student(
    user,
    student_id,
    *,
    resource="profile",
    business_date=None,
    fields=None,
    session=None,
    publication_id=None,
):
    store = session if session is not None else db.session
    key = _id(student_id)
    actor = _actor(user, store)
    if key is None or actor is None:
        return False
    if resource == "report":
        if fields is not None or _id(publication_id) is None:
            return False
        return (
            store.scalar(
                report_scope(actor, session=store)
                .where(
                    TermResult.student_id == key,
                    TermResult.publication_id == publication_id,
                )
                .with_only_columns(TermResult.id)
                .limit(1)
            )
            is not None
        )
    allowed_fields = (
        ROSTER_FIELDS
        if actor.role == "teacher" or resource in {"roster", "schedule"}
        else PROFILE_FIELDS
    )
    if fields is not None and (
        isinstance(fields, str) or not set(fields) <= allowed_fields
    ):
        return False
    query = student_scope(
        actor, resource=resource, business_date=business_date, session=store
    ).where(StudentProfile.id == key)
    with store.no_autoflush:
        return (
            store.scalar(query.with_only_columns(StudentProfile.id).limit(1))
            is not None
        )


def report_scope(user, *, session=None):
    """Current immutable reports only. Roster membership grants no report access.

    A school's profile archival does not erase an authenticated person's history;
    live account mapping and current verified guardian authority are rechecked.
    No historical-revision purpose/workflow is enabled by this query.
    """
    store = session if session is not None else db.session
    actor = _actor(user, store)
    query = (
        select(TermResult)
        .join(Term, Term.id == TermResult.term_id)
        .join(StudentProfile, StudentProfile.id == TermResult.student_id)
        .where(
            Term.current_publication_id == TermResult.publication_id,
            Term.status.in_(("published", "locked", "archived")),
            exists(
                select(ResultPublication.id)
                .where(
                    ResultPublication.id == TermResult.publication_id,
                    ResultPublication.term_id == Term.id,
                    ResultPublication.status == "published",
                )
                .correlate(TermResult, Term)
            ),
        )
    )
    if actor is None or actor.role not in {"academic_admin", "student", "parent"}:
        return query.where(False)
    if actor.role == "academic_admin":
        return query
    if actor.role == "student":
        return query.where(StudentProfile.user_id == actor.id)
    return query.where(
        exists(
            select(GuardianLink.id)
            .join(GuardianProfile, GuardianProfile.id == GuardianLink.guardian_id)
            .where(
                GuardianLink.student_id == StudentProfile.id,
                GuardianLink.status == "active",
                GuardianLink.verified_by.is_not(None),
                GuardianLink.verified_at.is_not(None),
                GuardianLink.revoked_at.is_(None),
                GuardianProfile.user_id == actor.id,
                GuardianProfile.is_active.is_(True),
                GuardianProfile.deleted_at.is_(None),
            )
        )
    )


def can_teacher_manage_slot(
    user,
    slot_id,
    *,
    session_date=None,
    action="mark_attendance",
    now=None,
    session=None,
):
    store = session if session is not None else db.session
    actor = _actor(user, store)
    key = _id(slot_id)
    when = session_date or _today(now)
    if (
        actor is None
        or actor.role != "teacher"
        or key is None
        or type(when) is not date
        or action not in {"view", "open_attendance", "mark_attendance"}
    ):
        return False
    query = (
        select(TimetableSlot, Term)
        .join(
            TeachingAssignment,
            TeachingAssignment.id == TimetableSlot.teaching_assignment_id,
        )
        .join(ClassSection, ClassSection.id == TeachingAssignment.class_section_id)
        .join(Term, Term.id == ClassSection.term_id)
        .where(
            TimetableSlot.id == key,
            TimetableSlot.status == "active",
            TimetableSlot.start_date <= when,
            TimetableSlot.end_exclusive > when,
            TeachingAssignment.id.in_(
                _teacher_assignments(actor, when).with_only_columns(
                    TeachingAssignment.id
                )
            ),
        )
    )
    with store.no_autoflush:
        result = store.execute(query.execution_options(populate_existing=True)).first()
    if result is None:
        return False
    slot, term = result
    if action == "view":
        return True
    if (
        session_date is None
        or when > _today(now)
        or when.weekday() != slot.weekday
        or term.status != "open"
    ):
        return False
    moment = now or datetime.now(timezone.utc)
    with store.no_autoflush:
        occurrence = store.scalar(
            select(AttendanceSession)
            .execution_options(populate_existing=True)
            .where(
                AttendanceSession.timetable_slot_id == key,
                AttendanceSession.local_date == when,
            )
        )
        policy = (
            store.get(GradingPolicy, term.grading_policy_id, populate_existing=True)
            if term.grading_policy_id
            else None
        )
    # Opening is a separate, explicit held-lesson confirmation in the service.
    # The normal mark action still requires a persisted, policy-bound occurrence.
    if policy is None or policy.status != "frozen" or policy.term_id != term.id:
        return False
    if action == "mark_attendance" and (
        occurrence is None
        or occurrence.status not in {"draft", "submitted"}
        or occurrence.grading_policy_id != policy.id
    ):
        return False
    if action == "open_attendance" and occurrence is not None:
        return False
    hours = policy.attendance_rules.get("edit_window_hours")
    if type(hours) is not int or not 0 < hours <= 24 * 365:
        return False
    start = datetime.combine(when, slot.start_time, tzinfo=BUSINESS_ZONE)
    scheduled_end = datetime.combine(when, slot.end_time, tzinfo=BUSINESS_ZONE)
    return start <= moment < scheduled_end + timedelta(hours=hours)


def can_teacher_grade_assessment(
    user,
    assessment_id,
    *,
    gradebook_id=None,
    student_id=None,
    enrollment_id=None,
    expected_version=None,
    action="grade",
    session=None,
):
    store = session if session is not None else db.session
    actor = _actor(user, store)
    key = _id(assessment_id)
    if (
        actor is None
        or actor.role != "teacher"
        or key is None
        or action not in {"view", "grade"}
    ):
        return False
    if action == "grade" and any(
        _id(v) is None for v in (gradebook_id, student_id, enrollment_id)
    ):
        return False
    with store.no_autoflush:
        assessment = store.get(Assessment, key, populate_existing=True)
        if assessment is None:
            return False
        offering = store.get(
            PolicySubject, assessment.policy_subject_id, populate_existing=True
        )
        policy = store.get(
            GradingPolicy, offering.grading_policy_id, populate_existing=True
        )
        term = store.get(Term, policy.term_id, populate_existing=True)
        if policy.status != "frozen" or term.grading_policy_id != policy.id:
            return False
        query = (
            select(Gradebook)
            .join(
                TeachingAssignment,
                TeachingAssignment.id == Gradebook.teaching_assignment_id,
            )
            .join(ClassSection, ClassSection.id == TeachingAssignment.class_section_id)
            .where(
                Gradebook.grading_policy_id == policy.id,
                ClassSection.term_id == term.id,
                TeachingAssignment.curriculum_subject_id
                == offering.curriculum_subject_id,
                TeachingAssignment.id.in_(
                    _teacher_assignments(
                        actor, assessment.local_date
                    ).with_only_columns(TeachingAssignment.id)
                ),
            )
        )
        if gradebook_id is not None:
            if _id(gradebook_id) is None:
                return False
            query = query.where(Gradebook.id == _id(gradebook_id))
        books = store.scalars(query.execution_options(populate_existing=True)).all()
        if action == "view":
            return bool(books)
        if len(books) != 1 or books[0].status != "draft" or term.status != "open":
            return False
        book = books[0]
        assignment = store.get(
            TeachingAssignment, book.teaching_assignment_id, populate_existing=True
        )
        placement = store.scalar(
            select(Enrollment)
            .execution_options(populate_existing=True)
            .join(StudentProfile, StudentProfile.id == Enrollment.student_id)
            .where(
                Enrollment.id == _id(enrollment_id),
                Enrollment.student_id == _id(student_id),
                Enrollment.class_section_id == assignment.class_section_id,
                Enrollment.start_date <= assessment.local_date,
                Enrollment.end_exclusive > assessment.local_date,
            )
        )
        if placement is None:
            return False
        existing = store.scalar(
            select(StudentScore)
            .execution_options(populate_existing=True)
            .where(
                StudentScore.student_id == _id(student_id),
                StudentScore.assessment_id == key,
            )
        )
        if existing is None:
            return expected_version is None
        return (
            existing.gradebook_id == book.id
            and existing.enrollment_id == placement.id
            and type(expected_version) is int
            and existing.version == expected_version
        )
