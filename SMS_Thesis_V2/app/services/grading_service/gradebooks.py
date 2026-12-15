"""Gradebook lifecycle: creation, score entry, submission, review, and reopening."""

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
from app.services.attendance_service import _text
from app.services.grading_service.common import log_audit
from app.services.grading_service.common import (
    MAX_CELLS,
    MAX_ROWS,
    STATES,
    _read,
    _row,
    _score_snapshot,
    number,
    transaction,
)
from app.services.grading_service.policies import _policy, _validate_policy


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
