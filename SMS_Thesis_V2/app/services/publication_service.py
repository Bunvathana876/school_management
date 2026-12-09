"""Reviewable initial demonstration publication; all writes share one transaction."""

import hashlib
import json
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from werkzeug.exceptions import BadRequest, Conflict, Forbidden

from app.extensions import db
from app.models import (
    AcademicYear,
    AttendanceRecord,
    AttendanceSession,
    ClassSection,
    CorrectionRequest,
    Curriculum,
    Enrollment,
    Gradebook,
    GradeLevel,
    GradingPolicy,
    ResultPublication,
    SchoolSetting,
    StudentProfile,
    StudentScore,
    TeacherProfile,
    TeachingAssignment,
    Term,
    TermResult,
    TermResultSubject,
    TimetableSlot,
)
from app.security import policies, sessions
from app.services import academic_service as academic
from app.services import attendance_service as attendance
from app.services import grading_service as grading
from app.services.audit_service import log_audit
from app.services.pdf_service import report_contract

PUBLISH_ACTION = "academic.results.publish"
MAX_STUDENTS = 500
MAX_SOURCES = 100000
TEMPLATE_VERSION = "k12-sample-v1"
CALCULATION_VERSION = "decimal-half-up-competition-v1"


def plain(value):
    if isinstance(value, (Decimal, date, datetime)):
        return str(value)
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    return value


def digest(value):
    return hashlib.sha256(
        json.dumps(
            plain(value), sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def _source_versions(store, term, student_ids, sections):
    """Include versions as well as values: even an edit/revert invalidates review."""
    assignments = select(TeachingAssignment.id).where(
        TeachingAssignment.class_section_id.in_(sections)
    )
    slots = select(TimetableSlot.id).where(
        TimetableSlot.teaching_assignment_id.in_(assignments)
    )
    occurrences = select(AttendanceSession.id).where(
        AttendanceSession.timetable_slot_id.in_(slots)
    )
    books = select(Gradebook.id).where(
        Gradebook.teaching_assignment_id.in_(assignments)
    )
    queries = [
        (Term, Term.id == term.id),
        (AcademicYear, AcademicYear.id == term.academic_year_id),
        (ClassSection, ClassSection.id.in_(sections)),
        (Enrollment, Enrollment.class_section_id.in_(sections)),
        (TeachingAssignment, TeachingAssignment.id.in_(assignments)),
        (TimetableSlot, TimetableSlot.id.in_(slots)),
        (AttendanceSession, AttendanceSession.id.in_(occurrences)),
        (AttendanceRecord, AttendanceRecord.attendance_session_id.in_(occurrences)),
        (Gradebook, Gradebook.id.in_(books)),
        (StudentScore, StudentScore.gradebook_id.in_(books)),
        (CorrectionRequest, CorrectionRequest.term_id == term.id),
        (StudentProfile, StudentProfile.id.in_(student_ids)),
    ]
    manifest = []
    for model, condition in queries:
        remaining = MAX_SOURCES - len(manifest)
        rows = store.execute(
            select(model.id, model.version)
            .where(condition)
            .order_by(model.id)
            .limit(remaining + 1)
        ).all()
        if len(rows) > remaining:
            raise Conflict("Publication exceeds the 100,000-source limit.")
        manifest.extend([model.__tablename__, key, version] for key, version in rows)
    return manifest


def _collect(store, actor, term_id):
    term = academic.get_row(store, Term, grading.identifier(term_id))
    if (
        term.status != "open"
        or term.current_publication_id is not None
        or term.program_type != "k12_khmer"
    ):
        raise Conflict("Only an unpublished open K–12 term can be prepared.")
    if academic.today() < term.end_exclusive:
        raise Conflict("The term must have ended before publication.")
    if (term.end_exclusive - term.start_date).days > 366:
        raise Conflict("Publication supports terms of at most 366 days.")
    policy = store.get(GradingPolicy, term.grading_policy_id)
    if policy is None or not policy.is_demo:
        raise Conflict("This workflow issues demonstration reports only.")
    attendance._policy(store, term)
    offerings, exams = grading._validate_policy(store, policy, term)
    sections = store.scalars(
        select(ClassSection)
        .where(ClassSection.term_id == term.id)
        .order_by(ClassSection.id)
        .limit(101)
    ).all()
    if not sections or len(sections) > 100:
        raise Conflict("Publication requires 1–100 class sections.")
    ids = [s.id for s in sections]
    count = store.scalar(
        select(func.count())
        .select_from(Enrollment)
        .where(
            Enrollment.class_section_id.in_(ids),
            Enrollment.start_date <= term.end_exclusive - timedelta(days=1),
            Enrollment.end_exclusive > term.end_exclusive - timedelta(days=1),
        )
    )
    if not 1 <= count <= MAX_STUDENTS:
        raise Conflict("Publish a complete term cohort of 1–500 students.")
    if store.scalar(
        select(Gradebook.id)
        .join(TeachingAssignment)
        .where(
            TeachingAssignment.class_section_id.in_(ids), Gradebook.status != "approved"
        )
        .limit(1)
    ):
        raise Conflict("Every term gradebook must be approved before publication.")
    students = store.scalars(
        select(Enrollment.student_id).where(
            Enrollment.class_section_id.in_(ids),
            Enrollment.start_date <= term.end_exclusive - timedelta(days=1),
            Enrollment.end_exclusive > term.end_exclusive - timedelta(days=1),
        )
    ).all()
    manifest = _source_versions(store, term, students, ids)
    settings = dict(store.execute(select(SchoolSetting.key, SchoolSetting.value)).all())
    year = store.get(AcademicYear, term.academic_year_id)
    context = {
        **report_contract(),
        "school_name_kh": settings.get("school_name_kh", "សាលាសាកល្បង"),
        "school_name_en": settings.get("school_name_en", "Demonstration School"),
        "year": year.name,
        "term": term.name,
        "term_code": term.code,
        "cohort_date": str(term.end_exclusive - timedelta(days=1)),
        "template_version": TEMPLATE_VERSION,
        "calculation_version": CALCULATION_VERSION,
        "is_demo": True,
        "policy_id": policy.id,
        "policy_version": policy.policy_version,
        "thresholds": policy.thresholds,
        "pass_threshold": str(policy.pass_threshold),
        "attendance_rules": policy.attendance_rules,
    }
    all_rows = []
    subject_lookup = {p.id: (p, cs, subject) for p, cs, subject in offerings}
    for section in sections:
        computed = grading._calculate_class_results(store, section.id)
        if computed["incomplete"]:
            raise Conflict(
                f"{section.code}: complete and approve every assessment for every cohort student."
            )
        curriculum = store.get(Curriculum, section.curriculum_id)
        grade = store.get(GradeLevel, curriculum.grade_level_id)
        teacher = (
            store.get(TeacherProfile, section.homeroom_teacher_id)
            if section.homeroom_teacher_id
            else None
        )
        for entry in computed["rows"]:
            summary = attendance._calculate_student_attendance(
                store, actor, entry["student_id"], term.id
            )
            if any(
                summary["overall"][k]
                for k in ("missing_sessions", "draft_sessions", "incomplete_sessions")
            ):
                raise Conflict(
                    f"{section.code} / {entry['code']}: finish all scheduled attendance before publication."
                )
            attendance_snapshot = plain(
                {"overall": summary["overall"], "subjects": summary["subjects"]}
            )
            marks = store.scalars(
                select(StudentScore).where(
                    StudentScore.student_id == entry["student_id"],
                    StudentScore.assessment_id.in_([e.id for e in exams]),
                )
            ).all()
            effective = grading._effective(store, marks)
            score_index = {s.assessment_id: s for s in marks}
            subjects = []
            for detail in entry["subjects"]:
                offering, cs, subject = subject_lookup[detail["policy_subject_id"]]
                evidence = []
                for exam in (e for e in exams if e.policy_subject_id == offering.id):
                    score = score_index[exam.id]
                    value = effective[score.id]
                    book = store.get(Gradebook, score.gradebook_id)
                    evidence.append(
                        {
                            "subject_average_exact": str(detail["percentage"]),
                            "assessment_id": exam.id,
                            "code": exam.code,
                            "name": exam.name,
                            "kind": exam.kind,
                            "date": str(exam.local_date),
                            "max_score": str(exam.max_score),
                            "weight": str(exam.weight),
                            "score": str(value.score),
                            "original_score_id": score.id,
                            "score_version": score.version,
                            "gradebook_id": book.id,
                            "gradebook_version": book.version,
                            "correction_id": value.correction_id,
                            "enrollment_id": score.enrollment_id,
                        }
                    )
                subjects.append(
                    {
                        "curriculum_subject_id": cs.id,
                        "name_kh": subject.name_kh,
                        "name_en": subject.name_en,
                        "coefficient": offering.coefficient,
                        "average": detail["percentage"].quantize(
                            Decimal("0.00000000000000000001"), rounding=ROUND_HALF_UP
                        ),
                        "assessment_snapshot": evidence,
                    }
                )
            if not 1 <= len(subjects) <= 50 or any(
                len(s["assessment_snapshot"]) > 100 for s in subjects
            ):
                raise Conflict(
                    "Each report supports 1–50 subjects and at most 100 assessments per subject."
                )
            all_rows.append(
                {
                    "student_id": entry["student_id"],
                    "term_id": term.id,
                    "grading_policy_id": policy.id,
                    "cohort_section_id": section.id,
                    "average": entry["value"]["average"],
                    "letter_grade": entry["value"]["letter"],
                    "passed": entry["value"]["passed"],
                    "rank": entry["rank"],
                    "cohort_size": len(computed["rows"]),
                    "identity_snapshot": {
                        "student_code": entry["code"],
                        "name_kh": entry["name_kh"],
                        "name_en": entry["name_en"] or "",
                        "section_code": section.code,
                        "section_kh": section.name_kh,
                        "section_en": section.name_en or "",
                        "grade_kh": grade.name_kh,
                        "grade_en": grade.name_en,
                        "stream": curriculum.stream,
                        "homeroom_kh": teacher.full_name_kh if teacher else "",
                        "homeroom_en": (teacher.full_name_en or "") if teacher else "",
                    },
                    "attendance_snapshot": attendance_snapshot,
                    "subjects": subjects,
                }
            )
    if len(all_rows) != count:
        raise Conflict("The complete cohort changed. Review again.")
    source_digest = digest([manifest, context, all_rows])
    return {
        "term": term,
        "context": context,
        "rows": all_rows,
        "source_digest": source_digest,
    }


def preview(term_id):
    with grading.transaction("academic_admin") as (store, actor):
        result = _collect(store, actor, term_id)
        log_audit(
            actor.id,
            "READ",
            "result_publications",
            None,
            session=store,
            reason="Complete demonstration publication preview",
        )
        return result


def stage(term_id, values):
    with grading.transaction("academic_admin") as (store, actor):
        data = _collect(store, actor, term_id)
        if data["source_digest"] != values.get("source_digest"):
            raise Conflict(
                "Source data changed since preview. Reload and review again."
            )
        if (
            store.scalar(
                select(func.count())
                .select_from(ResultPublication)
                .where(
                    ResultPublication.creator_id == actor.id,
                    ResultPublication.status == "staged",
                    ResultPublication.expires_at > sessions.now_utc(),
                )
            )
            >= 5
        ):
            raise Conflict("At most five unexpired publication proposals may be open.")
        remarks = values.get("remarks", [])
        if len(remarks) != len(data["rows"]) or {
            r.get("student_id") for r in remarks
        } != {r["student_id"] for r in data["rows"]}:
            raise BadRequest("Review the exact complete student roster.")
        notes = {
            r["student_id"]: attendance._text(r.get("remark"), maximum=500)
            for r in remarks
        }
        reason = attendance._text(values.get("reason"), minimum=10)
        now = sessions.now_utc()
        row = ResultPublication(
            term_id=term_id,
            creator_id=actor.id,
            creator_auth_version=actor.auth_version,
            expires_at=now + timedelta(minutes=15),
            created_at=now,
            idempotency_key=str(uuid4()),
            source_digest=data["source_digest"],
            expected_term_version=data["term"].version,
            student_count=len(data["rows"]),
            context_snapshot=plain(data["context"]),
            reason=reason,
        )
        store.add(row)
        store.flush()
        for entry in data["rows"]:
            values = {k: v for k, v in entry.items() if k != "subjects"}
            result = TermResult(
                publication_id=row.id, remarks=notes[entry["student_id"]], **values
            )
            store.add(result)
            store.flush()
            store.add_all(
                TermResultSubject(term_result_id=result.id, **subject)
                for subject in entry["subjects"]
            )
        store.flush()
        log_audit(
            actor.id,
            "CREATE",
            "result_publications",
            row.id,
            new_data={
                "term_id": term_id,
                "status": "staged",
                "student_count": row.student_count,
            },
            session=store,
            reason=reason,
        )
        return row.id


def publication_scope(actor, publication_id):
    if actor.role != "academic_admin" or type(publication_id) is not int:
        return False
    with Session(db.engine) as store:
        row = store.get(ResultPublication, publication_id)
        return (
            row is not None
            and row.creator_id == actor.id
            and row.creator_auth_version == actor.auth_version
        )


def _owned(store, actor, key):
    row = academic.get_row(store, ResultPublication, grading.identifier(key))
    if row.creator_id != actor.id or row.creator_auth_version != actor.auth_version:
        raise Forbidden()
    return row


def review(publication_id):
    with grading.transaction("academic_admin") as (store, actor):
        row = _owned(store, actor, publication_id)
        if row.status == "staged" and sessions.now_utc() >= row.expires_at:
            raise Conflict("Publication preview expired. Prepare another review.")
        results = store.scalars(
            select(TermResult)
            .where(TermResult.publication_id == row.id)
            .order_by(TermResult.cohort_section_id, TermResult.rank, TermResult.id)
        ).all()
        subjects = store.scalars(
            select(TermResultSubject)
            .join(TermResult)
            .where(TermResult.publication_id == row.id)
            .order_by(TermResultSubject.id)
        ).all()
        log_audit(
            actor.id,
            "READ",
            "result_publications",
            row.id,
            session=store,
            reason="Exact complete publication reviewed",
        )
        return {"publication": row, "results": results, "subjects": subjects}


def publish(publication_id, confirmed):
    if confirmed is not True:
        raise BadRequest("Explicitly confirm publication and term locking.")
    with grading.transaction("academic_admin", step_up_action=PUBLISH_ACTION) as (
        store,
        actor,
    ):
        row = _owned(store, actor, publication_id)
        if row.status == "published":
            return row.term_id
        if sessions.now_utc() >= row.expires_at:
            raise Conflict("Publication preview expired. Prepare another review.")
        data = _collect(store, actor, row.term_id)
        if (
            data["source_digest"] != row.source_digest
            or data["term"].version != row.expected_term_version
        ):
            raise Conflict(
                "Source data changed after review. Prepare a fresh publication."
            )
        row.status = "published"
        row.approved_by = actor.id
        row.published_at = sessions.now_utc()
        store.flush()
        term = data["term"]
        term.current_publication_id = row.id
        term.status = "locked"
        store.flush()
        log_audit(
            actor.id,
            "RESULTS_PUBLISHED",
            "result_publications",
            row.id,
            old_data={"status": "staged"},
            new_data={
                "status": "published",
                "term_id": term.id,
                "revision": row.revision,
                "student_count": row.student_count,
            },
            session=store,
            reason=row.reason,
        )
        log_audit(
            actor.id,
            "UPDATE",
            "terms",
            term.id,
            old_data={"status": "open", "current_publication_id": None},
            new_data={"status": "locked", "current_publication_id": row.id},
            session=store,
            reason="Reviewed initial demonstration publication locks term",
        )
        return term.id


def directory():
    with grading.transaction("academic_admin") as (store, actor):
        rows = store.scalars(
            select(Term)
            .where(Term.program_type == "k12_khmer")
            .order_by(Term.id.desc())
            .limit(100)
        ).all()
        log_audit(
            actor.id,
            "READ",
            "result_publications",
            None,
            session=store,
            reason="Publication directory",
        )
        return rows


def report_directory():
    with grading.transaction("academic_admin", "student", "parent") as (store, actor):
        rows = store.execute(
            policies.report_scope(actor, session=store)
            .add_columns(ResultPublication.context_snapshot)
            .join(ResultPublication, ResultPublication.id == TermResult.publication_id)
            .order_by(TermResult.id.desc())
            .limit(501)
        ).all()
        if len(rows) > 500:
            raise Conflict(
                "The report directory supports at most 500 records; larger catalogs require an additional filtered view."
            )
        log_audit(
            actor.id,
            "READ",
            "term_results",
            None,
            session=store,
            reason="Authorized current report directory",
        )
        return rows
