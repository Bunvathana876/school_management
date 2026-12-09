"""Requested sample catalog only; no intake, enrollment or course grading module."""

from app.extensions import db
from app.models.base import Identity, Mutable, SoftRemoval, soft_removal_check


class CourseProgram(Identity, Mutable, SoftRemoval, db.Model):
    __tablename__ = "course_programs"
    code = db.Column(db.String(40), nullable=False)
    program_version = db.Column(db.Integer, nullable=False)
    name_kh = db.Column(db.Unicode(150), nullable=False)
    name_en = db.Column(db.String(150), nullable=False)
    is_demo = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )
    __table_args__ = (
        soft_removal_check(),
        db.UniqueConstraint("code", "program_version"),
        db.CheckConstraint("program_version > 0", name="positive_program_version"),
    )
