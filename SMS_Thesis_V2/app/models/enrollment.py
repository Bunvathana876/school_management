"""Dated placements and teaching assignments preserve historical eligibility."""

from app.extensions import db
from app.models.base import Identity, Mutable, choices, date_interval, fk


class ClassSection(Identity, Mutable, db.Model):
    __tablename__ = "class_sections"
    term_id = fk("terms.id")
    curriculum_id = fk("curricula.id")
    code = db.Column(db.String(40), nullable=False)
    name_kh = db.Column(db.Unicode(150), nullable=False, default="", server_default="")
    name_en = db.Column(db.String(150))
    homeroom_teacher_id = fk("teacher_profiles.id", nullable=True)
    default_room_id = fk("classrooms.id", nullable=True)
    max_students = db.Column(db.Integer, nullable=False)
    status = db.Column(
        db.String(16), nullable=False, default="active", server_default="active"
    )
    __table_args__ = (
        db.UniqueConstraint("term_id", "code"),
        db.CheckConstraint("max_students > 0", name="positive_capacity"),
        choices("status", ("active", "archived")),
    )


class Enrollment(Identity, Mutable, db.Model):
    __tablename__ = "enrollments"
    student_id = fk("student_profiles.id")
    class_section_id = fk("class_sections.id")
    start_date = db.Column(db.Date, nullable=False)
    end_exclusive = db.Column(db.Date, nullable=False)
    status = db.Column(
        db.String(16), nullable=False, default="active", server_default="active"
    )
    reason = db.Column(db.String(500), nullable=False)
    created_by = fk("users.id")
    __table_args__ = (
        date_interval(),
        choices("status", ("active", "transferred", "withdrawn", "completed")),
        db.UniqueConstraint("student_id", "class_section_id", "start_date"),
    )


class TeachingAssignment(Identity, Mutable, db.Model):
    __tablename__ = "teaching_assignments"
    teacher_id = fk("teacher_profiles.id")
    class_section_id = fk("class_sections.id")
    curriculum_subject_id = fk("curriculum_subjects.id")
    start_date = db.Column(db.Date, nullable=False)
    end_exclusive = db.Column(db.Date, nullable=False)
    status = db.Column(
        db.String(16), nullable=False, default="active", server_default="active"
    )
    __table_args__ = (date_interval(), choices("status", ("active", "ended")))
