"""Grading policy creation, subject offerings, assessments, and freezing."""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from werkzeug.exceptions import BadRequest, Conflict, Forbidden

from app.models import (
    Assessment,
    ClassSection,
    CurriculumSubject,
    Gradebook,
    GradingPolicy,
    PolicySubject,
    Subject,
    Term,
)
from app.security import sessions
from app.services import academic_service as academic
from app.services import rules
from app.services.attendance_service import _text
from app.services.grading_service.common import log_audit
from app.services.grading_service.common import (
    FREEZE_ACTION,
    KINDS,
    MAX_CELLS,
    MAX_ROWS,
    _read,
    _row,
    number,
    transaction,
)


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
