"""Minimal school profiles and separately verified guardian authority."""

from app.extensions import db
from app.models.base import (
    Identity,
    Mutable,
    SoftRemoval,
    UTCDateTime,
    choices,
    fk,
    soft_removal_check,
)


class PersonFields:
    full_name_kh = db.Column(db.Unicode(150), nullable=False)
    full_name_en = db.Column(db.String(150))


class StudentProfile(Identity, Mutable, SoftRemoval, PersonFields, db.Model):
    __tablename__ = "student_profiles"
    student_code = db.Column(db.String(40), nullable=False, unique=True)
    user_id = fk("users.id", nullable=True, unique=True)
    gender = db.Column(db.String(24))
    date_of_birth = db.Column(db.Date)
    phone = db.Column(db.String(32))
    email = db.Column(db.String(254))
    status = db.Column(
        db.String(24), nullable=False, default="active", server_default="active"
    )
    __table_args__ = (
        soft_removal_check(),
        choices("status", ("active", "withdrawn", "graduated")),
    )


class TeacherProfile(Identity, Mutable, SoftRemoval, PersonFields, db.Model):
    __tablename__ = "teacher_profiles"
    teacher_code = db.Column(db.String(40), nullable=False, unique=True)
    user_id = fk("users.id", nullable=True, unique=True)
    gender = db.Column(db.String(24))
    phone = db.Column(db.String(32))
    email = db.Column(db.String(254))
    __table_args__ = (soft_removal_check(),)


class GuardianProfile(Identity, Mutable, SoftRemoval, PersonFields, db.Model):
    __tablename__ = "guardian_profiles"
    guardian_code = db.Column(db.String(40), nullable=False, unique=True)
    user_id = fk("users.id", nullable=True, unique=True)
    phone = db.Column(db.String(32))
    email = db.Column(db.String(254))
    __table_args__ = (soft_removal_check(),)


class GuardianLink(Identity, Mutable, db.Model):
    __tablename__ = "guardian_links"
    guardian_id = fk("guardian_profiles.id")
    student_id = fk("student_profiles.id")
    relationship_kh = db.Column(db.Unicode(80), nullable=False)
    relationship_en = db.Column(db.String(80))
    status = db.Column(
        db.String(16), nullable=False, default="pending", server_default="pending"
    )
    verified_by = fk("users.id", nullable=True)
    verified_at = db.Column(UTCDateTime())
    verification_reference = db.Column(db.String(120))
    revoked_at = db.Column(UTCDateTime())
    __table_args__ = (
        choices("status", ("pending", "active", "revoked")),
        db.CheckConstraint(
            "status <> 'active' OR (verified_by IS NOT NULL AND verified_at IS NOT NULL AND verification_reference IS NOT NULL AND verification_reference <> '' AND revoked_at IS NULL)",
            name="active_verified",
        ),
        db.CheckConstraint(
            "(status = 'revoked') = (revoked_at IS NOT NULL)", name="revocation_state"
        ),
        db.Index(
            "uq_guardian_links_active_pair",
            "guardian_id",
            "student_id",
            unique=True,
            postgresql_where=db.text("status = 'active'"),
        ),
    )
