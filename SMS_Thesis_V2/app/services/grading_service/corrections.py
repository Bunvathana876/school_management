"""Approved score corrections and unpublished class result previews."""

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
    Enrollment,
    Gradebook,
    PolicySubject,
    StudentProfile,
    StudentScore,
    Subject,
    Term,
)
from app.security import policies, sessions
from app.services import academic_service as academic
from app.services import rules
from app.services.attendance_service import _text
from app.services.grading_service.common import log_audit
from app.services.grading_service.common import (
    CORRECTION_ACTION,
    max_result_cells,
    MAX_ROWS,
    STATES,
    _read,
    _row,
    _score_snapshot,
    calculate_k12,
    number,
    transaction,
)
from app.services.grading_service.gradebooks import _book, _effective
from app.services.grading_service.policies import _policy, _policy_rules, _validate_policy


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
    if len(students) * len(exam_ids) > max_result_cells():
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
