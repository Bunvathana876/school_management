"""Immutable publication evidence and typed attendance/score amendments."""

from sqlalchemy.dialects.postgresql import JSONB

from app.extensions import db
from app.models.base import ExactNumeric, Identity, Mutable, UTCDateTime, choices, fk


class ResultPublication(Identity, Mutable, db.Model):
    __tablename__ = "result_publications"
    term_id = fk("terms.id")
    revision = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    previous_publication_id = fk("result_publications.id", nullable=True)
    status = db.Column(
        db.String(16), nullable=False, default="staged", server_default="staged"
    )
    creator_id = fk("users.id")
    creator_auth_version = db.Column(db.Integer, nullable=False)
    approved_by = fk("users.id", nullable=True)
    published_at = db.Column(UTCDateTime())
    expires_at = db.Column(UTCDateTime(), nullable=False)
    idempotency_key = db.Column(db.String(36), nullable=False, unique=True)
    source_digest = db.Column(db.String(64), nullable=False)
    expected_term_version = db.Column(db.Integer, nullable=False)
    student_count = db.Column(db.Integer, nullable=False)
    context_snapshot = db.Column(JSONB, nullable=False)
    reason = db.Column(db.Unicode(500), nullable=False)
    __table_args__ = (
        choices("status", ("staged", "published")),
        db.CheckConstraint(
            "revision = 1 AND previous_publication_id IS NULL",
            name="initial_revision_only",
        ),
        db.CheckConstraint(
            "student_count BETWEEN 1 AND 500 AND creator_auth_version > 0 AND expected_term_version > 0",
            name="bounds",
        ),
        db.CheckConstraint(
            "source_digest ~ '^[a-f0-9]{64}$' AND char_length(btrim(reason)) BETWEEN 10 AND 500",
            name="review_metadata",
        ),
        db.CheckConstraint(
            "expires_at > created_at AND expires_at <= created_at + interval '15 minutes'",
            name="expiry",
        ),
        db.CheckConstraint(
            "(status='staged' AND approved_by IS NULL AND published_at IS NULL) OR (status='published' AND approved_by=creator_id AND published_at IS NOT NULL AND published_at >= created_at)",
            name="state",
        ),
        db.CheckConstraint(
            "jsonb_typeof(context_snapshot)='object' AND octet_length(context_snapshot::text)<=32768",
            name="context_bound",
        ),
        db.Index(
            "uq_publication_published_revision",
            "term_id",
            "revision",
            unique=True,
            postgresql_where=db.text("status='published'"),
        ),
    )


class TermResult(Identity, db.Model):
    __tablename__ = "term_results"
    publication_id = fk("result_publications.id")
    student_id = fk("student_profiles.id")
    term_id = fk("terms.id")
    grading_policy_id = fk("grading_policies.id")
    cohort_section_id = fk("class_sections.id")
    average = db.Column(ExactNumeric(5, 2), nullable=False)
    letter_grade = db.Column(db.String(1), nullable=False)
    passed = db.Column(db.Boolean, nullable=False)
    rank = db.Column(db.Integer, nullable=False)
    cohort_size = db.Column(db.Integer, nullable=False)
    identity_snapshot = db.Column(JSONB, nullable=False)
    attendance_snapshot = db.Column(JSONB, nullable=False)
    remarks = db.Column(db.Unicode(500), nullable=False, default="", server_default="")
    __table_args__ = (
        db.UniqueConstraint("publication_id", "student_id"),
        db.CheckConstraint(
            "average BETWEEN 0 AND 100 AND rank BETWEEN 1 AND cohort_size AND cohort_size BETWEEN 1 AND 500",
            name="result_bounds",
        ),
        choices("letter_grade", tuple("ABCDEF")),
        db.CheckConstraint(
            "jsonb_typeof(identity_snapshot)='object' AND octet_length(identity_snapshot::text)<=8192 AND jsonb_typeof(attendance_snapshot)='object' AND octet_length(attendance_snapshot::text)<=131072",
            name="snapshot_bounds",
        ),
    )


class TermResultSubject(Identity, db.Model):
    __tablename__ = "term_result_subjects"
    term_result_id = fk("term_results.id")
    curriculum_subject_id = fk("curriculum_subjects.id")
    name_kh = db.Column(db.Unicode(150), nullable=False)
    name_en = db.Column(db.String(150), nullable=False)
    coefficient = db.Column(ExactNumeric(12, 4), nullable=False)
    average = db.Column(ExactNumeric(24, 20), nullable=False)
    assessment_snapshot = db.Column(JSONB, nullable=False)
    __table_args__ = (
        db.UniqueConstraint("term_result_id", "curriculum_subject_id"),
        db.CheckConstraint(
            "average BETWEEN 0 AND 100 AND coefficient > 0 AND coefficient < 'Infinity'::numeric",
            name="numeric_bounds",
        ),
        db.CheckConstraint(
            "jsonb_typeof(assessment_snapshot)='array' AND jsonb_array_length(assessment_snapshot) BETWEEN 1 AND 100 AND octet_length(assessment_snapshot::text)<=65536",
            name="assessment_bounds",
        ),
    )


class CorrectionRequest(Identity, Mutable, db.Model):
    __tablename__ = "correction_requests"
    term_id = fk("terms.id")
    target_table = db.Column(db.String(32), nullable=False)
    target_id = fk("attendance_records.id", nullable=True)
    target_score_id = fk("student_scores.id", nullable=True)
    previous_correction_id = fk("correction_requests.id", nullable=True)
    expected_record_version = db.Column(db.Integer, nullable=False)
    expected_session_version = db.Column(db.Integer)
    expected_gradebook_version = db.Column(db.Integer)
    old_data = db.Column(JSONB, nullable=False)
    proposed_change = db.Column(JSONB, nullable=False)
    reason = db.Column(db.Unicode(500), nullable=False)
    status = db.Column(
        db.String(16), nullable=False, default="pending", server_default="pending"
    )
    initiator_id = fk("users.id")
    initiator_auth_version = db.Column(db.Integer, nullable=False)
    reviewer_id = fk("users.id", nullable=True)
    reviewed_at = db.Column(UTCDateTime())
    expires_at = db.Column(UTCDateTime(), nullable=False)
    __table_args__ = (
        choices("target_table", ("attendance_records", "student_scores")),
        db.CheckConstraint(
            "(target_table = 'attendance_records' AND target_id IS NOT NULL AND target_score_id IS NULL AND expected_session_version IS NOT NULL AND expected_gradebook_version IS NULL) OR (target_table = 'student_scores' AND target_id IS NULL AND target_score_id IS NOT NULL AND expected_session_version IS NULL AND expected_gradebook_version IS NOT NULL)",
            name="typed_target",
        ),
        choices("status", ("pending", "applied", "rejected")),
        db.CheckConstraint(
            "expected_record_version > 0 AND coalesce(expected_session_version,1) > 0 AND coalesce(expected_gradebook_version,1) > 0 AND initiator_auth_version > 0",
            name="positive_versions",
        ),
        db.CheckConstraint(
            "char_length(btrim(reason)) BETWEEN 10 AND 500", name="reason_length"
        ),
        db.CheckConstraint(
            "expires_at > created_at AND expires_at <= created_at + interval '15 minutes'",
            name="expiry_bounds",
        ),
        db.CheckConstraint(
            "jsonb_typeof(old_data) = 'object' AND jsonb_typeof(proposed_change) = 'object' AND octet_length(old_data::text) <= 4096 AND octet_length(proposed_change::text) <= 4096",
            name="payload_bounds",
        ),
        db.CheckConstraint(
            "(status = 'pending' AND reviewer_id IS NULL AND reviewed_at IS NULL) OR (status IN ('applied','rejected') AND reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL AND reviewed_at >= created_at)",
            name="review_state",
        ),
    )
