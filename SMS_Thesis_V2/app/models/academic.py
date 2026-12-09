"""Versioned K–12 references; academic policy is never a global setting."""

from sqlalchemy.dialects.postgresql import JSONB, ExcludeConstraint

from app.extensions import db
from app.models.base import (
    Identity,
    Mutable,
    SoftRemoval,
    choices,
    date_interval,
    fk,
    soft_removal_check,
)


class AcademicYear(Identity, Mutable, db.Model):
    __tablename__ = "academic_years"
    code = db.Column(db.String(40), nullable=False, unique=True)
    name = db.Column(db.Unicode(100), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_exclusive = db.Column(db.Date, nullable=False)
    is_current = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    status = db.Column(
        db.String(16), nullable=False, default="setup", server_default="setup"
    )
    __table_args__ = (
        date_interval(),
        choices("status", ("setup", "open", "closed", "archived")),
        db.Index(
            "uq_academic_years_current",
            "is_current",
            unique=True,
            postgresql_where=db.text("is_current"),
        ),
        ExcludeConstraint(
            (db.func.daterange(start_date, end_exclusive, "[)"), "&&"),
            name="ex_academic_years_dates",
            using="gist",
        ),
    )


class Term(Identity, Mutable, db.Model):
    __tablename__ = "terms"
    academic_year_id = fk("academic_years.id")
    code = db.Column(db.String(40), nullable=False)
    name = db.Column(db.Unicode(100), nullable=False)
    program_type = db.Column(
        db.String(16), nullable=False, default="k12_khmer", server_default="k12_khmer"
    )
    start_date = db.Column(db.Date, nullable=False)
    end_exclusive = db.Column(db.Date, nullable=False)
    status = db.Column(
        db.String(16), nullable=False, default="setup", server_default="setup"
    )
    grading_policy_id = db.Column(
        db.BigInteger,
        db.ForeignKey("grading_policies.id", ondelete="RESTRICT", use_alter=True),
        index=True,
    )
    current_publication_id = db.Column(
        db.BigInteger,
        db.ForeignKey("result_publications.id", ondelete="RESTRICT", use_alter=True),
        index=True,
    )
    __table_args__ = (
        db.UniqueConstraint("academic_year_id", "code"),
        date_interval(),
        choices("program_type", ("k12_khmer", "short_course")),
        choices("status", ("setup", "open", "published", "locked", "archived")),
        ExcludeConstraint(
            (db.func.daterange(start_date, end_exclusive, "[)"), "&&"),
            where=db.text("program_type = 'k12_khmer'"),
            name="ex_terms_k12_dates",
            using="gist",
        ),
    )


class GradeLevel(Identity, Mutable, SoftRemoval, db.Model):
    __tablename__ = "grade_levels"
    code = db.Column(db.String(40), nullable=False, unique=True)
    name_kh = db.Column(db.Unicode(100), nullable=False)
    name_en = db.Column(db.String(100), nullable=False)
    education_level = db.Column(db.String(24), nullable=False)
    ordinal = db.Column(db.SmallInteger, nullable=False, unique=True)
    __table_args__ = (
        soft_removal_check(),
        db.CheckConstraint("ordinal > 0", name="positive_ordinal"),
        choices("education_level", ("primary", "lower_secondary", "upper_secondary")),
    )


class Curriculum(Identity, Mutable, SoftRemoval, db.Model):
    __tablename__ = "curricula"
    grade_level_id = fk("grade_levels.id")
    stream = db.Column(db.String(24), nullable=False)
    curriculum_version = db.Column(
        db.Integer, nullable=False, default=1, server_default="1"
    )
    effective_date = db.Column(db.Date, nullable=False)
    __table_args__ = (
        soft_removal_check(),
        db.UniqueConstraint("grade_level_id", "stream", "curriculum_version"),
        db.CheckConstraint(
            "curriculum_version > 0", name="positive_curriculum_version"
        ),
        choices("stream", ("general", "science", "social_science")),
    )


class Subject(Identity, Mutable, SoftRemoval, db.Model):
    __tablename__ = "subjects"
    code = db.Column(db.String(40), nullable=False, unique=True)
    name_kh = db.Column(db.Unicode(150), nullable=False)
    name_en = db.Column(db.String(150), nullable=False)
    __table_args__ = (soft_removal_check(),)


class CurriculumSubject(Identity, Mutable, db.Model):
    __tablename__ = "curriculum_subjects"
    curriculum_id = fk("curricula.id")
    subject_id = fk("subjects.id")
    is_required = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )
    __table_args__ = (db.UniqueConstraint("curriculum_id", "subject_id"),)


class Classroom(Identity, Mutable, SoftRemoval, db.Model):
    __tablename__ = "classrooms"
    room_code = db.Column(db.String(40), nullable=False, unique=True)
    label = db.Column(db.Unicode(100), nullable=False)
    building = db.Column(db.Unicode(100))
    capacity = db.Column(db.Integer, nullable=False)
    __table_args__ = (
        soft_removal_check(),
        db.CheckConstraint("capacity > 0", name="positive_capacity"),
    )


class SchoolSetting(Mutable, db.Model):
    __tablename__ = "school_settings"
    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(JSONB, nullable=False)
    updated_by = fk("users.id")
    __table_args__ = (
        choices(
            "key",
            (
                "school_name_kh",
                "school_name_en",
                "report_heading_kh",
                "report_heading_en",
            ),
        ),
        db.CheckConstraint(
            "jsonb_typeof(value) = 'string' AND length(value #>> '{}') BETWEEN 1 AND 200",
            name="bounded_text_value",
        ),
    )
