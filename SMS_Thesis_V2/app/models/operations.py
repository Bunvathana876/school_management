"""Dated attendance, assessments, gradebook lifecycle and score provenance."""

from app.extensions import db
from app.models.base import ExactNumeric, Identity, Mutable, UTCDateTime, choices, fk


class AttendanceSession(Identity, Mutable, db.Model):
    __tablename__ = "attendance_sessions"
    timetable_slot_id = fk("timetable_slots.id")
    # NULL is reserved for legacy occurrences whose policy provenance is unknown.
    grading_policy_id = fk("grading_policies.id", nullable=True)
    local_date = db.Column(db.Date, nullable=False)
    scheduled_end_at = db.Column(UTCDateTime(), nullable=False)
    status = db.Column(
        db.String(16), nullable=False, default="draft", server_default="draft"
    )
    submitted_by = fk("users.id", nullable=True)
    submitted_at = db.Column(UTCDateTime())
    __table_args__ = (
        db.UniqueConstraint("timetable_slot_id", "local_date"),
        choices("status", ("draft", "submitted", "locked", "cancelled")),
    )


class AttendanceRecord(Identity, Mutable, db.Model):
    __tablename__ = "attendance_records"
    attendance_session_id = fk("attendance_sessions.id")
    enrollment_id = fk("enrollments.id")
    status = db.Column(
        db.String(16), nullable=False, default="unmarked", server_default="unmarked"
    )
    remark = db.Column(db.Unicode(500))
    __table_args__ = (
        db.UniqueConstraint("attendance_session_id", "enrollment_id"),
        choices("status", ("unmarked", "present", "absent", "late", "excused")),
    )


class Assessment(Identity, Mutable, db.Model):
    __tablename__ = "assessments"
    policy_subject_id = fk("policy_subjects.id")
    code = db.Column(db.String(40), nullable=False)
    kind = db.Column(db.String(24), nullable=False)
    name = db.Column(db.Unicode(150), nullable=False)
    local_date = db.Column(db.Date, nullable=False)
    max_score = db.Column(ExactNumeric(12, 4), nullable=False)
    weight = db.Column(ExactNumeric(7, 4), nullable=False)
    __table_args__ = (
        db.UniqueConstraint("policy_subject_id", "code"),
        choices("kind", ("monthly_exam", "semester_exam", "quiz", "final_project")),
        db.CheckConstraint(
            "max_score > 0 AND max_score < 'Infinity'::numeric AND max_score <> 'NaN'::numeric",
            name="positive_maximum",
        ),
        db.CheckConstraint("weight > 0 AND weight <= 100", name="weight_range"),
    )


class Gradebook(Identity, Mutable, db.Model):
    __tablename__ = "gradebooks"
    teaching_assignment_id = fk("teaching_assignments.id")
    grading_policy_id = fk("grading_policies.id")
    status = db.Column(
        db.String(16), nullable=False, default="draft", server_default="draft"
    )
    submitted_by = fk("users.id", nullable=True)
    submitted_at = db.Column(UTCDateTime())
    reviewed_by = fk("users.id", nullable=True)
    reviewed_at = db.Column(UTCDateTime())
    return_reason = db.Column(db.String(500))
    __table_args__ = (
        db.UniqueConstraint("teaching_assignment_id", "grading_policy_id"),
        choices("status", ("draft", "submitted", "returned", "approved")),
    )


class StudentScore(Identity, Mutable, db.Model):
    __tablename__ = "student_scores"
    gradebook_id = fk("gradebooks.id")
    assessment_id = fk("assessments.id")
    student_id = fk("student_profiles.id")
    enrollment_id = fk("enrollments.id")
    status = db.Column(
        db.String(16), nullable=False, default="missing", server_default="missing"
    )
    score = db.Column(ExactNumeric(12, 4))
    recorded_by = fk("users.id")
    recorded_at = db.Column(UTCDateTime(), nullable=False, server_default=db.func.now())
    __table_args__ = (
        db.UniqueConstraint("student_id", "assessment_id"),
        choices("status", ("recorded", "missing", "absent", "exempt")),
        db.CheckConstraint(
            "(status = 'recorded' AND score IS NOT NULL AND score >= 0 AND score < 'Infinity'::numeric AND score <> 'NaN'::numeric) OR (status <> 'recorded' AND score IS NULL)",
            name="score_state",
        ),
    )
