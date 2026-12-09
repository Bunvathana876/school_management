"""Versioned assessment policies, owned gradebooks and unpublished Decimal previews."""

from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from werkzeug.exceptions import BadRequest, Conflict, Forbidden

from app.extensions import db
from app.models import (
    Assessment,
    ClassSection,
    CorrectionRequest,
    CurriculumSubject,
    Enrollment,
    Gradebook,
    GradingPolicy,
    PolicySubject,
    StudentProfile,
    StudentScore,
    Subject,
    TeacherProfile,
    TeachingAssignment,
    Term,
)
from app.security import policies, sessions
from app.services import academic_service as academic
from app.services import rules
from app.services.attendance_service import _text
from app.services.audit_service import log_audit

MAX_ROWS = 500
MAX_CELLS = 2000
MAX_RESULT_CELLS = 50000
KINDS = ("monthly_exam", "semester_exam", "quiz", "final_project")
STATES = (
    "missing",
    "recorded",
    "absent",
)  # Exemption/reweighting has no approved rule.
FREEZE_ACTION = "academic.policy.freeze"
CORRECTION_ACTION = "academic.grade.correction"


def transaction(*roles, **kwargs):
    return sessions.authorized_transaction(
        *roles, object_check=lambda actor, store: True, **kwargs
    )


def identifier(value):
    if type(value) is not int or not 0 < value < 2**63:
        raise BadRequest("Invalid record identifier.")
    return value


def number(value, *, minimum=Decimal(0), maximum=Decimal("99999999.9999")):
    try:
        if isinstance(value, str) and len(value) > 32:
            raise ValueError()
        result = rules.decimal_value(value)
        if not minimum <= result <= maximum or result.as_tuple().exponent < -4:
            raise ValueError()
        return result
    except (ValueError, TypeError):
        raise BadRequest(
            "Use a finite decimal within the allowed range, with at most four decimal places."
        ) from None


def calculate_short_course(marks, pass_threshold):
    """Pure percentage/pass-fail calculator only; no course enrollment or persistence."""
    threshold = number(pass_threshold, maximum=Decimal(100))
    percentage = rules.round_average(rules.subject_average(marks))
    return {"percentage": percentage, "passed": percentage >= threshold}


def calculate_k12(subjects, thresholds, pass_threshold):
    """(assessment marks, coefficient) pairs; exact intermediate, rounded final value."""
    values = [
        (rules.subject_average(marks), coefficient) for marks, coefficient in subjects
    ]
    average = rules.round_average(rules.term_average(values))
    return {
        "average": average,
        "letter": rules.letter_grade(average, thresholds),
        "passed": average >= number(pass_threshold, maximum=Decimal(100)),
        "subjects": [value for value, _ in values],
    }


def _read(store, actor, table, key, reason):
    log_audit(actor.id, "READ", table, key, session=store, reason=reason)


def _row(store, model, key):
    return academic.get_row(store, model, identifier(key))


def policy_scope(actor, policy_id, **kwargs):
    return academic.row_scope(actor, GradingPolicy, policy_id)


def term_scope(actor, term_id):
    return academic.row_scope(actor, Term, term_id)


def subject_scope(actor, offering_id):
    return academic.row_scope(actor, PolicySubject, offering_id)


def assessment_scope(actor, assessment_id):
    return academic.row_scope(actor, Assessment, assessment_id)


def class_scope(actor, section_id):
    return academic.row_scope(actor, ClassSection, section_id)


def _policy(store, policy_id, *, frozen=False, editable=False):
    policy = _row(store, GradingPolicy, policy_id)
    term = store.get(Term, policy.term_id)
    if term.program_type != "k12_khmer":
        raise Conflict("K–12 policies do not configure short-course intakes.")
    if editable and (policy.status != "draft" or term.status not in {"setup", "open"}):
        raise Conflict("Only a draft policy in an editable term can change.")
    if frozen and (policy.status != "frozen" or term.grading_policy_id != policy.id):
        raise Conflict("Select a complete frozen term policy before grading.")
    return policy, term


def _policy_rules(policy):
    if (
        policy.rounding_rule,
        policy.tie_rule,
        policy.cohort_rule,
        policy.missing_score_rule,
    ) != ("ROUND_HALF_UP_2DP", "competition", "term_end", "block_publication"):
        raise Conflict(
            "This policy uses unsupported rounding, cohort, tie or missing-score rules."
        )
    try:
        thresholds = [
            (label, rules.decimal_value(str(policy.thresholds[label])))
            for label in "ABCDEF"
        ]
        if set(policy.thresholds) != set("ABCDEF"):
            raise ValueError()
        rules.letter_grade(0, thresholds)
        rules.letter_grade(100, thresholds)
    except (ValueError, KeyError):
        raise Conflict("Use descending A–F bands with an F floor of zero.") from None
    return thresholds


def _policy_items(store, policy):
    offerings = store.execute(
        select(PolicySubject, CurriculumSubject, Subject)
        .join(
            CurriculumSubject,
            CurriculumSubject.id == PolicySubject.curriculum_subject_id,
        )
        .join(Subject, Subject.id == CurriculumSubject.subject_id)
        .where(PolicySubject.grading_policy_id == policy.id)
        .order_by(Subject.code, PolicySubject.id)
        .limit(MAX_ROWS + 1)
    ).all()
    if len(offerings) > MAX_ROWS:
        raise Conflict("Policy exceeds the 500-offering limit.")
    exams = store.scalars(
        select(Assessment)
        .join(PolicySubject)
        .where(PolicySubject.grading_policy_id == policy.id)
        .order_by(Assessment.local_date, Assessment.id)
        .limit(MAX_CELLS + 1)
    ).all()
    if len(exams) > MAX_CELLS:
        raise Conflict("Policy exceeds the 2,000-assessment limit.")
    return offerings, exams


def _validate_policy(store, policy, term):
    _policy_rules(policy)
    attendance = policy.attendance_rules
    if (
        type(attendance.get("edit_window_hours")) is not int
        or not 1 <= attendance["edit_window_hours"] <= 8760
        or type(attendance.get("include_excused")) is not bool
        or str(attendance.get("late_weight")) not in {"1", "1.0", "1.00"}
    ):
        raise Conflict(
            "Set explicit excused handling, late weight 1 and a valid attendance edit window."
        )
    offerings, exams = _policy_items(store, policy)
    required = set(
        store.scalars(
            select(CurriculumSubject.id)
            .join(
                ClassSection,
                ClassSection.curriculum_id == CurriculumSubject.curriculum_id,
            )
            .where(
                ClassSection.term_id == term.id, CurriculumSubject.is_required.is_(True)
            )
        )
    )
    if not required or not required <= {
        p.curriculum_subject_id for p, _, _ in offerings if p.is_required
    }:
        raise Conflict(
            "Configure all required curriculum subjects for this term’s classes."
        )
    if not offerings or any(
        sum((e.weight for e in exams if e.policy_subject_id == p.id), Decimal(0)) != 100
        for p, _, _ in offerings
    ):
        raise Conflict(
            "Every configured subject needs assessment weights totaling exactly 100%."
        )
    for exam in exams:
        if not term.start_date <= exam.local_date < term.end_exclusive:
            raise Conflict("Every assessment date must be within its term.")
    return offerings, exams


def policy_directory(term_id):
    with transaction("academic_admin") as (store, actor):
        term = _row(store, Term, term_id)
        rows = store.scalars(
            select(GradingPolicy)
            .where(GradingPolicy.term_id == term.id)
            .order_by(GradingPolicy.policy_version.desc())
            .limit(100)
        ).all()
        _read(
            store,
            actor,
            "grading_policies",
            None,
            "Term grading policy directory viewed",
        )
        return term, rows


def grading_home():
    with transaction("academic_admin") as (store, actor):
        terms = store.scalars(
            select(Term)
            .where(Term.program_type == "k12_khmer")
            .order_by(Term.start_date.desc())
            .limit(100)
        ).all()
        sections = store.scalars(
            select(ClassSection).order_by(ClassSection.id.desc()).limit(100)
        ).all()
        _read(
            store,
            actor,
            "grading_policies",
            None,
            "Grading setup and result preview directory",
        )
        return {"terms": terms, "sections": sections}


def policy_detail(policy_id):
    with transaction("academic_admin") as (store, actor):
        policy, term = _policy(store, policy_id)
        offerings, exams = _policy_items(store, policy)
        available = store.execute(
            select(CurriculumSubject, Subject)
            .join(Subject)
            .where(
                CurriculumSubject.curriculum_id.in_(
                    select(ClassSection.curriculum_id).where(
                        ClassSection.term_id == term.id
                    )
                )
            )
            .order_by(Subject.code)
            .limit(MAX_ROWS + 1)
        ).all()
        if len(available) > MAX_ROWS:
            raise Conflict("Too many curriculum subjects; narrow the term setup.")
        _read(
            store,
            actor,
            "grading_policies",
            policy.id,
            "Versioned policy configuration viewed",
        )
        return {
            "policy": policy,
            "term": term,
            "offerings": offerings,
            "exams": exams,
            "available": available,
        }


def save_policy(term_id, values, policy_id=None):
    with transaction("academic_admin") as (store, actor):
        term = _row(store, Term, term_id)
        if term.program_type != "k12_khmer" or term.status not in {"setup", "open"}:
            raise Conflict("Choose an editable K–12 term.")
        if policy_id:
            policy, _ = _policy(store, policy_id, editable=True)
            if policy.term_id != term.id:
                raise Forbidden()
            academic.version_check(policy, values.get("expected_version"))
            before = academic.snapshot(policy)
        else:
            if (
                store.scalar(
                    select(func.count())
                    .select_from(GradingPolicy)
                    .where(GradingPolicy.term_id == term.id)
                )
                >= 100
            ):
                raise Conflict("This term has reached its policy-version limit.")
            version = (
                store.scalar(
                    select(func.max(GradingPolicy.policy_version)).where(
                        GradingPolicy.term_id == term.id
                    )
                )
                or 0
            ) + 1
            policy = GradingPolicy(term_id=term.id, policy_version=version)
            before = None
        thresholds = {}
        for label in "ABCDEF":
            value = values.get("band_" + label)
            if type(value) is not int or not 0 <= value <= 100:
                raise BadRequest("Grade bands must be whole percentages in 0–100.")
            thresholds[label] = value
        policy.thresholds = thresholds
        policy.pass_threshold = number(
            values.get("pass_threshold"), maximum=Decimal(100)
        )
        policy.attendance_warning_threshold = number(
            values.get("attendance_warning_threshold"), maximum=Decimal(100)
        )
        hours = values.get("edit_window_hours")
        if type(hours) is not int or not 1 <= hours <= 8760:
            raise BadRequest("Invalid attendance window.")
        if type(values.get("include_excused")) is not bool:
            raise BadRequest("Choose explicit excused handling.")
        policy.attendance_rules = {
            "edit_window_hours": hours,
            "include_excused": values["include_excused"],
            "late_weight": "1",
        }
        policy.missing_score_rule = "block_publication"
        policy.rounding_rule = "ROUND_HALF_UP_2DP"
        policy.tie_rule = "competition"
        policy.cohort_rule = "term_end"
        # Only synthetic policies can be created here until school approval evidence is specified.
        policy.is_demo = True
        _policy_rules(policy)
        store.add(policy)
        store.flush()
        academic.audit(
            store,
            actor,
            policy,
            "UPDATE" if before else "CREATE",
            before,
            "Demonstration grading policy configured",
        )
        return policy.id


def save_offering(policy_id, values):
    with transaction("academic_admin") as (store, actor):
        policy, term = _policy(store, policy_id, editable=True)
        academic.version_check(policy, values.get("policy_version"))
        subject = _row(store, CurriculumSubject, values.get("curriculum_subject_id"))
        if not store.scalar(
            select(ClassSection.id)
            .where(
                ClassSection.term_id == term.id,
                ClassSection.curriculum_id == subject.curriculum_id,
            )
            .limit(1)
        ):
            raise Forbidden()
        row = store.scalar(
            select(PolicySubject).where(
                PolicySubject.grading_policy_id == policy.id,
                PolicySubject.curriculum_subject_id == subject.id,
            )
        )
        before = academic.snapshot(row) if row else None
        if row is None:
            row = PolicySubject(
                grading_policy_id=policy.id, curriculum_subject_id=subject.id
            )
        row.coefficient = number(
            values.get("coefficient"),
            minimum=Decimal("0.0001"),
            maximum=Decimal("999999.9999"),
        )
        row.is_required = bool(subject.is_required)
        store.add(row)
        store.flush()
        policy.updated_at = sessions.now_utc()
        store.flush()
        academic.audit(
            store,
            actor,
            row,
            "UPDATE" if before else "CREATE",
            before,
            "Versioned subject coefficient configured",
        )
        return row.id


def assessment_editor(offering_id, assessment_id=None):
    with transaction("academic_admin") as (store, actor):
        offering = _row(store, PolicySubject, offering_id)
        policy, term = _policy(store, offering.grading_policy_id)
        exam = _row(store, Assessment, assessment_id) if assessment_id else None
        if exam and exam.policy_subject_id != offering.id:
            raise Forbidden()
        _read(
            store, actor, "assessments", assessment_id, "Assessment definition viewed"
        )
        return offering, policy, term, exam


def save_assessment(offering_id, values, assessment_id=None):
    with transaction("academic_admin") as (store, actor):
        offering = _row(store, PolicySubject, offering_id)
        policy, term = _policy(store, offering.grading_policy_id, editable=True)
        academic.version_check(policy, values.get("policy_version"))
        exam = _row(store, Assessment, assessment_id) if assessment_id else None
        if exam and exam.policy_subject_id != offering.id:
            raise Forbidden()
        before = academic.snapshot(exam) if exam else None
        if exam:
            academic.version_check(exam, values.get("expected_version"))
        else:
            exam = Assessment(policy_subject_id=offering.id)
        code = _text(values.get("code"), minimum=1, maximum=40)
        if not all(
            c.isascii() and (c.isupper() or c.isdigit() or c in "-_") for c in code
        ):
            raise BadRequest(
                "Assessment codes use uppercase letters, digits, hyphens and underscores."
            )
        exam.code = code
        exam.name = _text(values.get("name"), minimum=1, maximum=150)
        if values.get("kind") not in KINDS:
            raise BadRequest("Choose a supported assessment type.")
        exam.kind = values["kind"]
        exam.local_date = values.get("local_date")
        if (
            type(exam.local_date) is not date
            or not term.start_date <= exam.local_date < term.end_exclusive
        ):
            raise BadRequest("Choose an assessment date inside this term.")
        exam.max_score = number(values.get("max_score"), minimum=Decimal("0.0001"))
        exam.weight = number(
            values.get("weight"), minimum=Decimal("0.0001"), maximum=Decimal(100)
        )
        total = store.scalar(
            select(func.coalesce(func.sum(Assessment.weight), 0)).where(
                Assessment.policy_subject_id == offering.id,
                Assessment.id != (exam.id or 0),
            )
        )
        if total + exam.weight > 100:
            raise Conflict(
                "Assessment weights cannot exceed 100%; freeze requires exactly 100%."
            )
        store.add(exam)
        store.flush()
        policy.updated_at = sessions.now_utc()
        store.flush()
        academic.audit(
            store,
            actor,
            exam,
            "UPDATE" if before else "CREATE",
            before,
            "Common curriculum assessment configured",
        )
        return exam.id


def freeze_policy(policy_id, expected_version, confirmed):
    if confirmed is not True:
        raise BadRequest("Confirm the exact policy version.")
    with transaction("academic_admin", step_up_action=FREEZE_ACTION) as (store, actor):
        policy, term = _policy(store, policy_id, editable=True)
        academic.version_check(policy, expected_version)
        _validate_policy(store, policy, term)
        if term.grading_policy_id and term.grading_policy_id != policy.id:
            raise Conflict(
                "A selected policy already exists. Replacing it requires a reviewed version/recalculation workflow."
            )
        before = academic.snapshot(policy)
        old_term = academic.snapshot(term)
        policy.status = "frozen"
        policy.approved_by = actor.id
        policy.frozen_at = sessions.now_utc()
        store.flush()
        term.grading_policy_id = policy.id
        store.flush()
        academic.audit(
            store,
            actor,
            policy,
            "UPDATE",
            before,
            "Complete demonstration policy frozen after explicit review",
        )
        academic.audit(
            store, actor, term, "UPDATE", old_term, "Frozen policy selected for term"
        )


def _book(store, actor, book_id):
    book = _row(store, Gradebook, book_id)
    policy, term = _policy(store, book.grading_policy_id, frozen=True)
    assignment = store.get(TeachingAssignment, book.teaching_assignment_id)
    offering = store.scalar(
        select(PolicySubject).where(
            PolicySubject.grading_policy_id == policy.id,
            PolicySubject.curriculum_subject_id == assignment.curriculum_subject_id,
        )
    )
    exams = store.scalars(
        select(Assessment)
        .where(
            Assessment.policy_subject_id == offering.id,
            Assessment.local_date >= assignment.start_date,
            Assessment.local_date < assignment.end_exclusive,
        )
        .order_by(Assessment.local_date, Assessment.id)
        .limit(101)
    ).all()
    if not exams or len(exams) > 100:
        raise Conflict("A gradebook must have 1–100 dated assessments.")
    if actor.role == "teacher" and not all(
        policies.can_teacher_grade_assessment(
            actor, e.id, action="view", gradebook_id=book.id, session=store
        )
        for e in exams
    ):
        raise Forbidden()
    section = store.get(ClassSection, assignment.class_section_id)
    subject = store.get(
        Subject,
        store.get(CurriculumSubject, assignment.curriculum_subject_id).subject_id,
    )
    return SimpleNamespace(
        book=book,
        policy=policy,
        term=term,
        assignment=assignment,
        offering=offering,
        exams=exams,
        section=section,
        subject=subject,
    )


def book_scope(actor, book_id, **kwargs):
    if actor.role == "academic_admin":
        return academic.row_scope(actor, Gradebook, book_id)
    if actor.role != "teacher":
        return False
    try:
        with Session(db.engine) as store:
            _book(store, actor, book_id)
        return True
    except (BadRequest, Conflict, Forbidden):
        return False


def _cells(store, data):
    students = store.execute(
        select(Enrollment, StudentProfile)
        .join(StudentProfile)
        .where(
            Enrollment.class_section_id == data.section.id,
            Enrollment.start_date < data.assignment.end_exclusive,
            Enrollment.end_exclusive > data.assignment.start_date,
        )
        .order_by(StudentProfile.student_code, Enrollment.id)
        .limit(MAX_ROWS + 1)
    ).all()
    if len(students) > MAX_ROWS:
        raise Conflict("Gradebook exceeds the 500-enrollment limit.")
    cells = []
    for enrollment, student in students:
        for exam in data.exams:
            if enrollment.start_date <= exam.local_date < enrollment.end_exclusive:
                cells.append(
                    SimpleNamespace(enrollment=enrollment, student=student, exam=exam)
                )
    if len(cells) > MAX_CELLS:
        raise Conflict("Gradebook exceeds the 2,000-cell limit.")
    return cells


def _effective(store, scores):
    ids = [s.id for s in scores]
    amendments = (
        store.scalars(
            select(CorrectionRequest)
            .where(
                CorrectionRequest.target_score_id.in_(ids),
                CorrectionRequest.status == "applied",
            )
            .order_by(CorrectionRequest.id)
        ).all()
        if ids
        else []
    )
    latest = {c.target_score_id: c for c in amendments}
    return {
        s.id: SimpleNamespace(
            status=latest[s.id].proposed_change["status"]
            if s.id in latest
            else s.status,
            score=Decimal(latest[s.id].proposed_change["score"])
            if s.id in latest
            else s.score,
            correction_id=latest[s.id].id if s.id in latest else None,
        )
        for s in scores
    }


def list_gradebooks():
    with transaction("teacher", "academic_admin") as (store, actor):
        query = (
            select(Gradebook, TeachingAssignment, ClassSection, Subject)
            .join(
                TeachingAssignment,
                TeachingAssignment.id == Gradebook.teaching_assignment_id,
            )
            .join(ClassSection, ClassSection.id == TeachingAssignment.class_section_id)
            .join(
                CurriculumSubject,
                CurriculumSubject.id == TeachingAssignment.curriculum_subject_id,
            )
            .join(Subject)
        )
        if actor.role == "teacher":
            query = query.join(
                TeacherProfile, TeacherProfile.id == TeachingAssignment.teacher_id
            ).where(
                TeacherProfile.user_id == actor.id,
                TeacherProfile.is_active.is_(True),
                TeacherProfile.deleted_at.is_(None),
                TeachingAssignment.status == "active",
                ClassSection.status == "active",
            )
        rows = store.execute(query.order_by(Gradebook.id.desc()).limit(101)).all()
        if len(rows) > 100:
            raise Conflict(
                "Gradebook directory exceeds 100 books; narrow the school setup."
            )
        _read(store, actor, "gradebooks", None, "Authorized gradebook directory viewed")
        return rows


def available_assignments():
    with transaction("academic_admin") as (store, actor):
        rows = store.execute(
            select(TeachingAssignment, ClassSection, Subject, TeacherProfile)
            .join(ClassSection, ClassSection.id == TeachingAssignment.class_section_id)
            .join(
                CurriculumSubject,
                CurriculumSubject.id == TeachingAssignment.curriculum_subject_id,
            )
            .join(Subject)
            .join(TeacherProfile, TeacherProfile.id == TeachingAssignment.teacher_id)
            .where(TeachingAssignment.status == "active")
            .limit(501)
        ).all()
        if len(rows) > 500:
            raise Conflict("Too many assignments for gradebook setup.")
        _read(store, actor, "gradebooks", None, "Gradebook assignment setup viewed")
        return rows


def create_gradebook(assignment_id):
    with transaction("academic_admin") as (store, actor):
        assignment = _row(store, TeachingAssignment, assignment_id)
        section = store.get(ClassSection, assignment.class_section_id)
        term = store.get(Term, section.term_id)
        if (
            term.status != "open"
            or assignment.status != "active"
            or section.status != "active"
            or not term.grading_policy_id
        ):
            raise Conflict(
                "Gradebooks need an active assignment/class in an open term with a frozen policy."
            )
        policy, _ = _policy(store, term.grading_policy_id, frozen=True)
        _validate_policy(store, policy, term)
        existing = store.scalar(
            select(Gradebook).where(
                Gradebook.teaching_assignment_id == assignment.id,
                Gradebook.grading_policy_id == policy.id,
            )
        )
        if existing:
            return existing.id
        book = Gradebook(
            teaching_assignment_id=assignment.id, grading_policy_id=policy.id
        )
        store.add(book)
        store.flush()
        _book(store, actor, book.id)
        academic.audit(
            store,
            actor,
            book,
            "CREATE",
            reason="Gradebook opened for dated teaching responsibility",
        )
        return book.id


def gradebook_detail(book_id, assessment_id=None):
    with transaction("teacher", "academic_admin") as (store, actor):
        data = _book(store, actor, book_id)
        exam = (
            next((e for e in data.exams if e.id == assessment_id), None)
            if assessment_id
            else data.exams[0]
        )
        if not exam:
            raise Forbidden()
        cells = _cells(store, data)
        scores = store.scalars(
            select(StudentScore).where(StudentScore.gradebook_id == data.book.id)
        ).all()
        indexed = {(s.assessment_id, s.enrollment_id): s for s in scores}
        effective = _effective(store, scores)
        rows = []
        for cell in cells:
            if cell.exam.id != exam.id:
                continue
            score = indexed.get((exam.id, cell.enrollment.id))
            value = (
                effective[score.id]
                if score
                else SimpleNamespace(status="missing", score=None, correction_id=None)
            )
            rows.append(SimpleNamespace(cell=cell, original=score, current=value))
        _read(store, actor, "gradebooks", book_id, "Scoped assessment gradebook viewed")
        return {
            "data": data,
            "exam": exam,
            "rows": rows,
            "can_edit": actor.role == "teacher"
            and data.book.status == "draft"
            and data.term.status == "open"
            and exam.local_date <= academic.today(),
        }


def save_scores(book_id, assessment_id, expected_version, values):
    with transaction("teacher") as (store, actor):
        data = _book(store, actor, book_id)
        academic.version_check(data.book, expected_version)
        exam = next((e for e in data.exams if e.id == assessment_id), None)
        if not exam or exam.local_date > academic.today():
            raise Conflict("Choose an assessment held on or before today.")
        if data.book.status != "draft" or data.term.status != "open":
            raise Conflict(
                "Submitted gradebooks are read-only; an administrator must review them."
            )
        cells = [c for c in _cells(store, data) if c.exam.id == exam.id]
        if type(values) is not list or len(values) > MAX_ROWS:
            raise BadRequest("Invalid score roster.")
        ids = [v.get("enrollment_id") for v in values if isinstance(v, dict)]
        if (
            len(ids) != len(values)
            or any(type(i) is not int for i in ids)
            or len(set(ids)) != len(ids)
            or set(ids) != {c.enrollment.id for c in cells}
        ):
            raise Conflict(
                "The dated score roster changed or contains duplicate/foreign students."
            )
        by_id = {c.enrollment.id: c for c in cells}
        for value in values:
            cell = by_id[value["enrollment_id"]]
            version = value.get("expected_version") or None
            if not policies.can_teacher_grade_assessment(
                actor,
                exam.id,
                gradebook_id=data.book.id,
                student_id=cell.student.id,
                enrollment_id=cell.enrollment.id,
                expected_version=version,
                session=store,
            ):
                raise Forbidden()
            score = store.scalar(
                select(StudentScore).where(
                    StudentScore.student_id == cell.student.id,
                    StudentScore.assessment_id == exam.id,
                )
            )
            before = _score_snapshot(score) if score else None
            status = value.get("status")
            raw = value.get("score")
            if status not in STATES:
                raise BadRequest(
                    "Choose recorded, missing or absent. Exempt/reweighting is not enabled."
                )
            numeric = (
                number(raw, maximum=exam.max_score) if status == "recorded" else None
            )
            if status != "recorded" and raw not in ("", None):
                raise BadRequest(
                    "Missing and absent scores must be blank; zero is a recorded score."
                )
            if score is None:
                score = StudentScore(
                    gradebook_id=data.book.id,
                    assessment_id=exam.id,
                    student_id=cell.student.id,
                    enrollment_id=cell.enrollment.id,
                )
            score.status = status
            score.score = numeric
            score.recorded_by = actor.id
            score.recorded_at = sessions.now_utc()
            store.add(score)
            store.flush()
            log_audit(
                actor.id,
                "UPDATE" if before else "CREATE",
                "student_scores",
                score.id,
                old_data=before,
                new_data=_score_snapshot(score),
                session=store,
                reason="Teacher saved dated assessment score",
            )
        before = academic.snapshot(data.book)
        data.book.updated_at = sessions.now_utc()
        store.flush()
        academic.audit(
            store, actor, data.book, "UPDATE", before, "Assessment draft saved"
        )


def _complete(store, data, *, approved=False):
    cells = _cells(store, data)
    if not cells:
        raise Conflict("This gradebook has no eligible assessment roster.")
    scores = store.scalars(
        select(StudentScore).where(StudentScore.gradebook_id == data.book.id)
    ).all()
    indexed = {(s.assessment_id, s.enrollment_id): s for s in scores}
    effective = _effective(store, scores)
    for cell in cells:
        score = indexed.get((cell.exam.id, cell.enrollment.id))
        if (
            cell.exam.local_date > academic.today()
            or not score
            or effective[score.id].status
            not in ({"recorded"} if approved else {"recorded", "absent"})
        ):
            raise Conflict(
                "Complete every eligible assessment first. Missing/future scores block submission; unresolved absence blocks approval/calculation."
            )
    return scores


def submit_gradebook(book_id, expected_version, confirmed):
    if confirmed is not True:
        raise BadRequest("Confirm review of the entire gradebook before submitting.")
    with transaction("teacher") as (store, actor):
        data = _book(store, actor, book_id)
        academic.version_check(data.book, expected_version)
        if data.book.status != "draft" or data.term.status != "open":
            raise Conflict("Only a draft in an open term can submit.")
        for cell in _cells(store, data):
            score = store.scalar(
                select(StudentScore).where(
                    StudentScore.student_id == cell.student.id,
                    StudentScore.assessment_id == cell.exam.id,
                )
            )
            if not policies.can_teacher_grade_assessment(
                actor,
                cell.exam.id,
                gradebook_id=book_id,
                student_id=cell.student.id,
                enrollment_id=cell.enrollment.id,
                expected_version=score.version if score else None,
                session=store,
            ):
                raise Forbidden()
        _complete(store, data)
        before = academic.snapshot(data.book)
        data.book.status = "submitted"
        data.book.submitted_by = actor.id
        data.book.submitted_at = sessions.now_utc()
        store.flush()
        academic.audit(
            store,
            actor,
            data.book,
            "UPDATE",
            before,
            "Teacher explicitly submitted complete gradebook for review",
        )


def review_gradebook(book_id, expected_version, operation, reason):
    reason = _text(reason, minimum=10)
    with transaction("academic_admin") as (store, actor):
        data = _book(store, actor, book_id)
        academic.version_check(data.book, expected_version)
        if (
            data.book.status != "submitted"
            or data.term.status != "open"
            or operation not in {"approve", "return"}
        ):
            raise Conflict("Review requires a submitted gradebook in an open term.")
        if operation == "approve":
            _complete(store, data, approved=True)
        elif store.scalar(
            select(CorrectionRequest.id)
            .join(StudentScore, StudentScore.id == CorrectionRequest.target_score_id)
            .where(
                StudentScore.gradebook_id == book_id,
                CorrectionRequest.status == "applied",
            )
            .limit(1)
        ):
            raise Conflict(
                "Amended scores retain their originals. Use another amendment instead of returning this gradebook."
            )
        before = academic.snapshot(data.book)
        data.book.status = "approved" if operation == "approve" else "returned"
        data.book.reviewed_by = actor.id
        data.book.reviewed_at = sessions.now_utc()
        data.book.return_reason = reason if operation == "return" else None
        store.flush()
        academic.audit(store, actor, data.book, "UPDATE", before, reason)


def reopen_gradebook(book_id, expected_version):
    with transaction("teacher") as (store, actor):
        data = _book(store, actor, book_id)
        academic.version_check(data.book, expected_version)
        if data.book.status != "returned" or data.term.status != "open":
            raise Conflict("Only an explicitly returned book can reopen.")
        before = academic.snapshot(data.book)
        data.book.status = "draft"
        store.flush()
        academic.audit(
            store,
            actor,
            data.book,
            "UPDATE",
            before,
            "Teacher reopened returned gradebook; prior review preserved in audit",
        )


def score_scope(actor, score_id):
    return academic.row_scope(actor, StudentScore, score_id)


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
                    CorrectionRequest.target_table == "student_scores",
                    CorrectionRequest.initiator_id == actor.id,
                    CorrectionRequest.initiator_auth_version == actor.auth_version,
                )
            )
            is not None
        )


def _score_base(store, actor, score_id):
    score = _row(store, StudentScore, score_id)
    data = _book(store, actor, score.gradebook_id)
    if data.book.status != "submitted" or data.term.status != "open":
        raise Conflict(
            "Amendments require submitted scores in an open unpublished term. Approved/published revisions need their separate workflow."
        )
    exam = store.get(Assessment, score.assessment_id)
    student = store.get(StudentProfile, score.student_id)
    return SimpleNamespace(
        score=score,
        data=data,
        exam=exam,
        student=student,
        current=_effective(store, [score])[score.id],
    )


def correction_editor(score_id):
    with transaction("academic_admin") as (store, actor):
        base = _score_base(store, actor, score_id)
        _read(
            store,
            actor,
            "student_scores",
            score_id,
            "Submitted score amendment prepared",
        )
        return base


def _score_payload(value):
    return {
        "status": value.status,
        "score": format(value.score, ".4f") if value.score is not None else None,
    }


def prepare_correction(score_id, values):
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
                "At most five pending amendments can be open; confirm or wait for expiry."
            )
        base = _score_base(store, actor, score_id)
        academic.version_check(base.score, values.get("record_version"))
        academic.version_check(base.data.book, values.get("book_version"))
        if (values.get("previous_correction_id") or None) != base.current.correction_id:
            raise Conflict("A newer amendment exists. Reload and review it.")
        numeric = number(values.get("score"), maximum=base.exam.max_score)
        proposed = {"status": "recorded", "score": format(numeric, ".4f")}
        old = _score_payload(base.current)
        if proposed == old:
            raise BadRequest("The proposed score is unchanged.")
        reason = _text(values.get("reason"), minimum=10)
        now = sessions.now_utc()
        row = CorrectionRequest(
            term_id=base.data.term.id,
            target_table="student_scores",
            target_score_id=base.score.id,
            expected_record_version=base.score.version,
            expected_gradebook_version=base.data.book.version,
            previous_correction_id=base.current.correction_id,
            old_data=old,
            proposed_change=proposed,
            reason=reason,
            initiator_id=actor.id,
            initiator_auth_version=actor.auth_version,
            created_at=now,
            expires_at=now + timedelta(minutes=15),
        )
        store.add(row)
        store.flush()
        academic.audit(
            store, actor, row, "CREATE", reason="Immutable score amendment staged"
        )
        return row.id


def _owned(store, actor, key):
    row = _row(store, CorrectionRequest, key)
    if (
        row.target_table != "student_scores"
        or row.initiator_id != actor.id
        or row.initiator_auth_version != actor.auth_version
    ):
        raise Forbidden()
    return row


def correction_review(correction_id):
    with transaction("academic_admin") as (store, actor):
        row = _owned(store, actor, correction_id)
        if row.status == "pending" and sessions.now_utc() >= row.expires_at:
            raise Conflict("This amendment expired. Prepare a new proposal.")
        _read(
            store,
            actor,
            "correction_requests",
            row.id,
            "Exact score amendment reviewed",
        )
        return row


def apply_correction(correction_id, confirmed):
    if confirmed is not True:
        raise BadRequest("Confirm this exact amendment.")
    with transaction("academic_admin", step_up_action=CORRECTION_ACTION) as (
        store,
        actor,
    ):
        row = _owned(store, actor, correction_id)
        if row.status == "applied":
            return store.get(StudentScore, row.target_score_id).gradebook_id
        if row.status != "pending" or sessions.now_utc() >= row.expires_at:
            raise Conflict("This proposal expired or is no longer pending.")
        base = _score_base(store, actor, row.target_score_id)
        academic.version_check(base.score, row.expected_record_version)
        academic.version_check(base.data.book, row.expected_gradebook_version)
        if (
            base.current.correction_id != row.previous_correction_id
            or row.old_data != _score_payload(base.current)
        ):
            raise Conflict("The score amendment base is stale.")
        before = academic.snapshot(row)
        row.status = "applied"
        row.reviewer_id = actor.id
        row.reviewed_at = sessions.now_utc()
        store.flush()
        # Advance book version so an approval page loaded before this amendment cannot approve it silently.
        book_before = academic.snapshot(base.data.book)
        base.data.book.updated_at = sessions.now_utc()
        store.flush()
        log_audit(
            actor.id,
            "GRADE_OVERRIDE",
            "student_scores",
            base.score.id,
            old_data={**row.old_data, "correction_id": row.previous_correction_id},
            new_data={**row.proposed_change, "correction_id": row.id},
            session=store,
            reason=row.reason,
        )
        academic.audit(
            store,
            actor,
            row,
            "UPDATE",
            before,
            "Score amendment applied; original retained",
        )
        academic.audit(
            store,
            actor,
            base.data.book,
            "UPDATE",
            book_before,
            "Score amendment requires renewed gradebook review",
        )
        return base.data.book.id


def calculate_class_results(section_id):
    """Authorized unpublished cohort preview; no snapshot writes."""
    with transaction("academic_admin") as (store, actor):
        result = _calculate_class_results(store, section_id)
        _read(
            store, actor, "gradebooks", None, "Unpublished cohort calculation preview"
        )
        return result


def _calculate_class_results(store, section_id):
    """Shared calculation inside the caller's authorized, locked transaction."""
    section = _row(store, ClassSection, section_id)
    term = store.get(Term, section.term_id)
    if term.status not in {"setup", "open"}:
        raise Conflict(
            "Published or locked terms require immutable result snapshots, not a live recalculation."
        )
    if not term.grading_policy_id:
        raise Conflict("A selected frozen policy is required.")
    policy, _ = _policy(store, term.grading_policy_id, frozen=True)
    thresholds = _policy_rules(policy)
    offerings, exams = _validate_policy(store, policy, term)
    offerings = [
        p for p, cs, _ in offerings if cs.curriculum_id == section.curriculum_id
    ]
    if not offerings:
        raise Conflict("No policy subjects match this curriculum.")
    cohort_date = term.end_exclusive - timedelta(days=1)
    students = store.scalars(
        select(StudentProfile)
        .join(Enrollment)
        .where(
            Enrollment.class_section_id == section.id,
            Enrollment.start_date <= cohort_date,
            Enrollment.end_exclusive > cohort_date,
        )
        .order_by(StudentProfile.student_code)
        .limit(MAX_ROWS + 1)
    ).all()
    if len(students) > MAX_ROWS:
        raise Conflict("Result cohort exceeds 500 students.")
    exam_ids = [e.id for e in exams if e.policy_subject_id in {p.id for p in offerings}]
    if len(students) * len(exam_ids) > MAX_RESULT_CELLS:
        raise Conflict("This cohort exceeds the 50,000-score preview limit.")
    score_rows = store.execute(
        select(StudentScore, Gradebook)
        .join(Gradebook)
        .where(
            StudentScore.student_id.in_([s.id for s in students]),
            StudentScore.assessment_id.in_(exam_ids),
        )
    ).all()
    effective = _effective(store, [s for s, _ in score_rows])
    index = {(s.student_id, s.assessment_id): (s, b) for s, b in score_rows}
    results = []
    for student in students:
        components = []
        blockers = []
        details = []
        for offering in offerings:
            marks = []
            for exam in [e for e in exams if e.policy_subject_id == offering.id]:
                pair = index.get((student.id, exam.id))
                if pair is None:
                    blockers.append(f"{exam.code}: missing eligible score")
                    continue
                score, book = pair
                value = effective[score.id]
                if book.status != "approved" or value.status != "recorded":
                    blockers.append(
                        f"{exam.code}: gradebook not approved or score unresolved"
                    )
                    continue
                marks.append(
                    rules.AssessmentMark(value.score, exam.max_score, exam.weight)
                )
            if len(marks) == len(
                [e for e in exams if e.policy_subject_id == offering.id]
            ):
                components.append((marks, offering.coefficient))
                details.append(
                    {
                        "policy_subject_id": offering.id,
                        "percentage": rules.subject_average(marks),
                        "coefficient": offering.coefficient,
                    }
                )
        value = (
            calculate_k12(components, thresholds, policy.pass_threshold)
            if not blockers
            else None
        )
        results.append(
            {
                "student_id": student.id,
                "code": student.student_code,
                "name_kh": student.full_name_kh,
                "name_en": student.full_name_en,
                "value": value,
                "subjects": details,
                "blockers": blockers,
            }
        )
    ranks = rules.competition_ranks(
        {
            str(r["student_id"]): r["value"]["average"] if r["value"] else None
            for r in results
        }
    )
    for result in results:
        result["rank"] = ranks[str(result["student_id"])]
    return {
        "section": section,
        "term": term,
        "policy": policy,
        "cohort_date": cohort_date,
        "rows": results,
        "incomplete": sum(bool(r["blockers"]) for r in results),
    }


def _score_snapshot(score):
    return {
        key: getattr(score, key)
        for key in (
            "gradebook_id",
            "assessment_id",
            "student_id",
            "enrollment_id",
            "status",
            "score",
            "recorded_by",
            "recorded_at",
        )
    }
