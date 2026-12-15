"""Shared constants, scopes, calculation helpers, and score snapshots for grading."""

from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import select
from werkzeug.exceptions import BadRequest

from app.extensions import db
from app.models import Assessment, ClassSection, GradingPolicy, PolicySubject, Term
from app.security import sessions
from app.services import academic_service as academic
from app.services import rules
import sys
from app.services.audit_service import log_audit as _default_log_audit


def log_audit(*args, **kwargs):
    pkg = sys.modules.get('app.services.grading_service')
    fn = getattr(pkg, 'log_audit', _default_log_audit) if pkg else _default_log_audit
    return fn(*args, **kwargs)


def max_result_cells():
    pkg = sys.modules.get('app.services.grading_service')
    return getattr(pkg, 'MAX_RESULT_CELLS', MAX_RESULT_CELLS) if pkg else MAX_RESULT_CELLS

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
