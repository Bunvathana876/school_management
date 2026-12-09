"""Term/version policies. Seed thresholds are draft examples, never official rules."""

from sqlalchemy.dialects.postgresql import JSONB
from app.extensions import db
from app.models.base import ExactNumeric, Identity, Mutable, UTCDateTime, choices, fk


class GradingPolicy(Identity, Mutable, db.Model):
    __tablename__ = "grading_policies"
    term_id = fk("terms.id")
    policy_version = db.Column(db.Integer, nullable=False)
    status = db.Column(
        db.String(16), nullable=False, default="draft", server_default="draft"
    )
    is_demo = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    thresholds = db.Column(JSONB, nullable=False)
    pass_threshold = db.Column(ExactNumeric(7, 4), nullable=False)
    attendance_warning_threshold = db.Column(ExactNumeric(7, 4), nullable=False)
    attendance_rules = db.Column(JSONB, nullable=False)
    missing_score_rule = db.Column(db.String(32), nullable=False)
    rounding_rule = db.Column(db.String(32), nullable=False)
    tie_rule = db.Column(db.String(32), nullable=False)
    cohort_rule = db.Column(db.String(32), nullable=False)
    approved_by = fk("users.id", nullable=True)
    frozen_at = db.Column(UTCDateTime())
    __table_args__ = (
        db.UniqueConstraint("term_id", "policy_version"),
        db.CheckConstraint("policy_version > 0", name="positive_policy_version"),
        choices("status", ("draft", "frozen")),
        db.CheckConstraint(
            "(status = 'frozen') = (frozen_at IS NOT NULL AND approved_by IS NOT NULL)",
            name="frozen_approved",
        ),
        db.CheckConstraint(
            "pass_threshold BETWEEN 0 AND 100 AND attendance_warning_threshold BETWEEN 0 AND 100",
            name="threshold_ranges",
        ),
        db.CheckConstraint(
            "jsonb_typeof(thresholds) = 'object' AND jsonb_typeof(attendance_rules) = 'object'",
            name="policy_objects",
        ),
    )


class PolicySubject(Identity, Mutable, db.Model):
    __tablename__ = "policy_subjects"
    grading_policy_id = fk("grading_policies.id")
    curriculum_subject_id = fk("curriculum_subjects.id")
    coefficient = db.Column(ExactNumeric(10, 4), nullable=False)
    is_required = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )
    __table_args__ = (
        db.UniqueConstraint("grading_policy_id", "curriculum_subject_id"),
        db.CheckConstraint(
            "coefficient > 0 AND coefficient < 'Infinity'::numeric AND coefficient <> 'NaN'::numeric",
            name="positive_coefficient",
        ),
    )
