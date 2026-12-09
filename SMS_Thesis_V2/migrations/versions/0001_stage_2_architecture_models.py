"""Stage 2 architecture models

Revision ID: 0001
Revises:
Create Date: 2026-12-03 09:30:32.132133

"""

from pathlib import Path

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Generated table DDL reviewed; custom types materialized as SQL types.
    op.create_table(
        "academic_years",
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.Unicode(length=100), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_exclusive", sa.Date(), nullable=False),
        sa.Column(
            "is_current", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "status", sa.String(length=16), server_default="setup", nullable=False
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        postgresql.ExcludeConstraint(
            (sa.text("daterange(start_date, end_exclusive, '[)')"), "&&"),
            using="gist",
            name="ex_academic_years_dates",
        ),
        sa.CheckConstraint(
            "status IN ('setup', 'open', 'closed', 'archived')",
            name=op.f("ck_academic_years_status_allowed"),
        ),
        sa.CheckConstraint(
            "start_date < end_exclusive",
            name=op.f("ck_academic_years_positive_interval"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_academic_years")),
        sa.UniqueConstraint("code", name=op.f("uq_academic_years_code")),
    )
    op.create_index(
        "uq_academic_years_current",
        "academic_years",
        ["is_current"],
        unique=True,
        postgresql_where=sa.text("is_current"),
    )
    op.create_table(
        "classrooms",
        sa.Column("room_code", sa.String(length=40), nullable=False),
        sa.Column("label", sa.Unicode(length=100), nullable=False),
        sa.Column("building", sa.Unicode(length=100), nullable=True),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "capacity > 0", name=op.f("ck_classrooms_positive_capacity")
        ),
        sa.CheckConstraint(
            "deleted_at IS NULL OR NOT is_active",
            name=op.f("ck_classrooms_removed_inactive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_classrooms")),
        sa.UniqueConstraint("room_code", name=op.f("uq_classrooms_room_code")),
    )
    op.create_table(
        "course_programs",
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("program_version", sa.Integer(), nullable=False),
        sa.Column("name_kh", sa.Unicode(length=150), nullable=False),
        sa.Column("name_en", sa.String(length=150), nullable=False),
        sa.Column(
            "is_demo", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "deleted_at IS NULL OR NOT is_active",
            name=op.f("ck_course_programs_removed_inactive"),
        ),
        sa.CheckConstraint(
            "program_version > 0",
            name=op.f("ck_course_programs_positive_program_version"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_course_programs")),
        sa.UniqueConstraint(
            "code", "program_version", name=op.f("uq_course_programs_code")
        ),
    )
    op.create_table(
        "grade_levels",
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name_kh", sa.Unicode(length=100), nullable=False),
        sa.Column("name_en", sa.String(length=100), nullable=False),
        sa.Column("education_level", sa.String(length=24), nullable=False),
        sa.Column("ordinal", sa.SmallInteger(), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "education_level IN ('primary', 'lower_secondary', 'upper_secondary')",
            name=op.f("ck_grade_levels_education_level_allowed"),
        ),
        sa.CheckConstraint(
            "deleted_at IS NULL OR NOT is_active",
            name=op.f("ck_grade_levels_removed_inactive"),
        ),
        sa.CheckConstraint(
            "ordinal > 0", name=op.f("ck_grade_levels_positive_ordinal")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_grade_levels")),
        sa.UniqueConstraint("code", name=op.f("uq_grade_levels_code")),
        sa.UniqueConstraint("ordinal", name=op.f("uq_grade_levels_ordinal")),
    )
    op.create_table(
        "subjects",
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name_kh", sa.Unicode(length=150), nullable=False),
        sa.Column("name_en", sa.String(length=150), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "deleted_at IS NULL OR NOT is_active",
            name=op.f("ck_subjects_removed_inactive"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_subjects")),
        sa.UniqueConstraint("code", name=op.f("uq_subjects_code")),
    )
    op.create_table(
        "users",
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("user_code", sa.String(length=40), nullable=False),
        sa.Column("login_normalized", sa.String(length=254), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("password_hash", sa.String(length=512), nullable=False),
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "failed_login_attempts", sa.Integer(), server_default="0", nullable=False
        ),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("auth_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("encrypted_mfa_secret", sa.LargeBinary(), nullable=True),
        sa.Column("mfa_key_version", sa.String(length=64), nullable=True),
        sa.Column(
            "mfa_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("mfa_last_accepted_step", sa.BigInteger(), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "login_normalized <> '' AND login_normalized = lower(btrim(login_normalized))",
            name=op.f("ck_users_normalized_login"),
        ),
        sa.CheckConstraint(
            "role IN ('super_admin', 'academic_admin', 'teacher', 'student', 'parent')",
            name=op.f("ck_users_role_allowed"),
        ),
        sa.CheckConstraint(
            "user_code ~ '^[A-Z0-9][A-Z0-9-]{0,39}$'", name=op.f("ck_users_code_format")
        ),
        sa.CheckConstraint(
            "NOT mfa_enabled AND encrypted_mfa_secret IS NULL AND mfa_key_version IS NULL AND mfa_last_accepted_step IS NULL",
            name=op.f("ck_users_mfa_not_provisioned"),
        ),
        sa.CheckConstraint(
            "deleted_at IS NULL OR NOT is_active",
            name=op.f("ck_users_removed_inactive"),
        ),
        sa.CheckConstraint(
            "failed_login_attempts >= 0 AND auth_version > 0",
            name=op.f("ck_users_auth_counters"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("login_normalized", name=op.f("uq_users_login_normalized")),
        sa.UniqueConstraint("user_code", name=op.f("uq_users_user_code")),
    )
    op.create_table(
        "audit_logs",
        sa.Column("actor_user_id", sa.BigInteger(), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=64), nullable=False),
        sa.Column("target_id", sa.String(length=128), nullable=True),
        sa.Column(
            "before_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column("after_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column(
            "source_context", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.CheckConstraint(
            "after_data IS NULL OR jsonb_typeof(after_data) = 'object'",
            name=op.f("ck_audit_logs_after_object"),
        ),
        sa.CheckConstraint(
            "before_data IS NULL OR jsonb_typeof(before_data) = 'object'",
            name=op.f("ck_audit_logs_before_object"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(source_context) = 'object'",
            name=op.f("ck_audit_logs_source_object"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_audit_logs_actor_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index(
        op.f("ix_audit_logs_actor_user_id"),
        "audit_logs",
        ["actor_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_audit_logs_request_id"), "audit_logs", ["request_id"], unique=False
    )
    op.create_table(
        "curricula",
        sa.Column("grade_level_id", sa.BigInteger(), nullable=False),
        sa.Column("stream", sa.String(length=24), nullable=False),
        sa.Column(
            "curriculum_version", sa.Integer(), server_default="1", nullable=False
        ),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "stream IN ('general', 'science', 'social_science')",
            name=op.f("ck_curricula_stream_allowed"),
        ),
        sa.CheckConstraint(
            "curriculum_version > 0",
            name=op.f("ck_curricula_positive_curriculum_version"),
        ),
        sa.CheckConstraint(
            "deleted_at IS NULL OR NOT is_active",
            name=op.f("ck_curricula_removed_inactive"),
        ),
        sa.ForeignKeyConstraint(
            ["grade_level_id"],
            ["grade_levels.id"],
            name=op.f("fk_curricula_grade_level_id_grade_levels"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_curricula")),
        sa.UniqueConstraint(
            "grade_level_id",
            "stream",
            "curriculum_version",
            name=op.f("uq_curricula_grade_level_id"),
        ),
    )
    op.create_index(
        op.f("ix_curricula_grade_level_id"),
        "curricula",
        ["grade_level_id"],
        unique=False,
    )
    op.create_table(
        "guardian_profiles",
        sa.Column("guardian_code", sa.String(length=40), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("full_name_kh", sa.Unicode(length=150), nullable=False),
        sa.Column("full_name_en", sa.String(length=150), nullable=True),
        sa.CheckConstraint(
            "deleted_at IS NULL OR NOT is_active",
            name=op.f("ck_guardian_profiles_removed_inactive"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_guardian_profiles_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_guardian_profiles")),
        sa.UniqueConstraint(
            "guardian_code", name=op.f("uq_guardian_profiles_guardian_code")
        ),
    )
    op.create_index(
        op.f("ix_guardian_profiles_user_id"),
        "guardian_profiles",
        ["user_id"],
        unique=True,
    )
    op.create_table(
        "school_settings",
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("value", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("updated_by", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "jsonb_typeof(value) = 'string' AND length(value #>> '{}') BETWEEN 1 AND 200",
            name=op.f("ck_school_settings_bounded_text_value"),
        ),
        sa.CheckConstraint(
            "key IN ('school_name_kh', 'school_name_en', 'report_heading_kh', 'report_heading_en')",
            name=op.f("ck_school_settings_key_allowed"),
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.id"],
            name=op.f("fk_school_settings_updated_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_school_settings")),
    )
    op.create_index(
        op.f("ix_school_settings_updated_by"),
        "school_settings",
        ["updated_by"],
        unique=False,
    )
    op.create_table(
        "student_profiles",
        sa.Column("student_code", sa.String(length=40), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("gender", sa.String(length=24), nullable=True),
        sa.Column("date_of_birth", sa.Date(), nullable=True),
        sa.Column(
            "status", sa.String(length=24), server_default="active", nullable=False
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("full_name_kh", sa.Unicode(length=150), nullable=False),
        sa.Column("full_name_en", sa.String(length=150), nullable=True),
        sa.CheckConstraint(
            "status IN ('active', 'withdrawn', 'graduated')",
            name=op.f("ck_student_profiles_status_allowed"),
        ),
        sa.CheckConstraint(
            "deleted_at IS NULL OR NOT is_active",
            name=op.f("ck_student_profiles_removed_inactive"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_student_profiles_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_student_profiles")),
        sa.UniqueConstraint(
            "student_code", name=op.f("uq_student_profiles_student_code")
        ),
    )
    op.create_index(
        op.f("ix_student_profiles_user_id"),
        "student_profiles",
        ["user_id"],
        unique=True,
    )
    op.create_table(
        "teacher_profiles",
        sa.Column("teacher_code", sa.String(length=40), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("full_name_kh", sa.Unicode(length=150), nullable=False),
        sa.Column("full_name_en", sa.String(length=150), nullable=True),
        sa.CheckConstraint(
            "deleted_at IS NULL OR NOT is_active",
            name=op.f("ck_teacher_profiles_removed_inactive"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_teacher_profiles_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_teacher_profiles")),
        sa.UniqueConstraint(
            "teacher_code", name=op.f("uq_teacher_profiles_teacher_code")
        ),
    )
    op.create_index(
        op.f("ix_teacher_profiles_user_id"),
        "teacher_profiles",
        ["user_id"],
        unique=True,
    )
    op.create_table(
        "terms",
        sa.Column("academic_year_id", sa.BigInteger(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.Unicode(length=100), nullable=False),
        sa.Column(
            "program_type",
            sa.String(length=16),
            server_default="k12_khmer",
            nullable=False,
        ),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_exclusive", sa.Date(), nullable=False),
        sa.Column(
            "status", sa.String(length=16), server_default="setup", nullable=False
        ),
        sa.Column("grading_policy_id", sa.BigInteger(), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        postgresql.ExcludeConstraint(
            (sa.text("daterange(start_date, end_exclusive, '[)')"), "&&"),
            where=sa.text("program_type = 'k12_khmer'"),
            using="gist",
            name="ex_terms_k12_dates",
        ),
        sa.CheckConstraint(
            "program_type IN ('k12_khmer', 'short_course')",
            name=op.f("ck_terms_program_type_allowed"),
        ),
        sa.CheckConstraint(
            "status IN ('setup', 'open', 'published', 'locked', 'archived')",
            name=op.f("ck_terms_status_allowed"),
        ),
        sa.CheckConstraint(
            "start_date < end_exclusive", name=op.f("ck_terms_positive_interval")
        ),
        sa.ForeignKeyConstraint(
            ["academic_year_id"],
            ["academic_years.id"],
            name=op.f("fk_terms_academic_year_id_academic_years"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_terms")),
        sa.UniqueConstraint(
            "academic_year_id", "code", name=op.f("uq_terms_academic_year_id")
        ),
    )
    op.create_index(
        op.f("ix_terms_academic_year_id"), "terms", ["academic_year_id"], unique=False
    )
    op.create_index(
        op.f("ix_terms_grading_policy_id"), "terms", ["grading_policy_id"], unique=False
    )
    op.create_table(
        "class_sections",
        sa.Column("term_id", sa.BigInteger(), nullable=False),
        sa.Column("curriculum_id", sa.BigInteger(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("homeroom_teacher_id", sa.BigInteger(), nullable=True),
        sa.Column("default_room_id", sa.BigInteger(), nullable=True),
        sa.Column("max_students", sa.Integer(), nullable=False),
        sa.Column(
            "status", sa.String(length=16), server_default="active", nullable=False
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'archived')",
            name=op.f("ck_class_sections_status_allowed"),
        ),
        sa.CheckConstraint(
            "max_students > 0", name=op.f("ck_class_sections_positive_capacity")
        ),
        sa.ForeignKeyConstraint(
            ["curriculum_id"],
            ["curricula.id"],
            name=op.f("fk_class_sections_curriculum_id_curricula"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["default_room_id"],
            ["classrooms.id"],
            name=op.f("fk_class_sections_default_room_id_classrooms"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["homeroom_teacher_id"],
            ["teacher_profiles.id"],
            name=op.f("fk_class_sections_homeroom_teacher_id_teacher_profiles"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["term_id"],
            ["terms.id"],
            name=op.f("fk_class_sections_term_id_terms"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_class_sections")),
        sa.UniqueConstraint("term_id", "code", name=op.f("uq_class_sections_term_id")),
    )
    op.create_index(
        op.f("ix_class_sections_curriculum_id"),
        "class_sections",
        ["curriculum_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_class_sections_default_room_id"),
        "class_sections",
        ["default_room_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_class_sections_homeroom_teacher_id"),
        "class_sections",
        ["homeroom_teacher_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_class_sections_term_id"), "class_sections", ["term_id"], unique=False
    )
    op.create_table(
        "curriculum_subjects",
        sa.Column("curriculum_id", sa.BigInteger(), nullable=False),
        sa.Column("subject_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "is_required", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.ForeignKeyConstraint(
            ["curriculum_id"],
            ["curricula.id"],
            name=op.f("fk_curriculum_subjects_curriculum_id_curricula"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["subject_id"],
            ["subjects.id"],
            name=op.f("fk_curriculum_subjects_subject_id_subjects"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_curriculum_subjects")),
        sa.UniqueConstraint(
            "curriculum_id",
            "subject_id",
            name=op.f("uq_curriculum_subjects_curriculum_id"),
        ),
    )
    op.create_index(
        op.f("ix_curriculum_subjects_curriculum_id"),
        "curriculum_subjects",
        ["curriculum_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_curriculum_subjects_subject_id"),
        "curriculum_subjects",
        ["subject_id"],
        unique=False,
    )
    op.create_table(
        "grading_policies",
        sa.Column("term_id", sa.BigInteger(), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column(
            "status", sa.String(length=16), server_default="draft", nullable=False
        ),
        sa.Column(
            "is_demo", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "thresholds", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("pass_threshold", sa.Numeric(precision=7, scale=4), nullable=False),
        sa.Column(
            "attendance_warning_threshold",
            sa.Numeric(precision=7, scale=4),
            nullable=False,
        ),
        sa.Column(
            "attendance_rules", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("missing_score_rule", sa.String(length=32), nullable=False),
        sa.Column("rounding_rule", sa.String(length=32), nullable=False),
        sa.Column("tie_rule", sa.String(length=32), nullable=False),
        sa.Column("cohort_rule", sa.String(length=32), nullable=False),
        sa.Column("approved_by", sa.BigInteger(), nullable=True),
        sa.Column("frozen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "(status = 'frozen') = (frozen_at IS NOT NULL AND approved_by IS NOT NULL)",
            name=op.f("ck_grading_policies_frozen_approved"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(thresholds) = 'object' AND jsonb_typeof(attendance_rules) = 'object'",
            name=op.f("ck_grading_policies_policy_objects"),
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'frozen')",
            name=op.f("ck_grading_policies_status_allowed"),
        ),
        sa.CheckConstraint(
            "pass_threshold BETWEEN 0 AND 100 AND attendance_warning_threshold BETWEEN 0 AND 100",
            name=op.f("ck_grading_policies_threshold_ranges"),
        ),
        sa.CheckConstraint(
            "policy_version > 0",
            name=op.f("ck_grading_policies_positive_policy_version"),
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["users.id"],
            name=op.f("fk_grading_policies_approved_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["term_id"],
            ["terms.id"],
            name=op.f("fk_grading_policies_term_id_terms"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_grading_policies")),
        sa.UniqueConstraint(
            "term_id", "policy_version", name=op.f("uq_grading_policies_term_id")
        ),
    )
    op.create_index(
        op.f("ix_grading_policies_approved_by"),
        "grading_policies",
        ["approved_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_grading_policies_term_id"),
        "grading_policies",
        ["term_id"],
        unique=False,
    )
    op.create_table(
        "guardian_links",
        sa.Column("guardian_id", sa.BigInteger(), nullable=False),
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("relationship_kh", sa.Unicode(length=80), nullable=False),
        sa.Column("relationship_en", sa.String(length=80), nullable=True),
        sa.Column(
            "status", sa.String(length=16), server_default="pending", nullable=False
        ),
        sa.Column("verified_by", sa.BigInteger(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verification_reference", sa.String(length=120), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "(status = 'revoked') = (revoked_at IS NOT NULL)",
            name=op.f("ck_guardian_links_revocation_state"),
        ),
        sa.CheckConstraint(
            "status <> 'active' OR (verified_by IS NOT NULL AND verified_at IS NOT NULL AND verification_reference IS NOT NULL AND verification_reference <> '' AND revoked_at IS NULL)",
            name=op.f("ck_guardian_links_active_verified"),
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'active', 'revoked')",
            name=op.f("ck_guardian_links_status_allowed"),
        ),
        sa.ForeignKeyConstraint(
            ["guardian_id"],
            ["guardian_profiles.id"],
            name=op.f("fk_guardian_links_guardian_id_guardian_profiles"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["student_profiles.id"],
            name=op.f("fk_guardian_links_student_id_student_profiles"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["verified_by"],
            ["users.id"],
            name=op.f("fk_guardian_links_verified_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_guardian_links")),
    )
    op.create_index(
        op.f("ix_guardian_links_guardian_id"),
        "guardian_links",
        ["guardian_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_guardian_links_student_id"),
        "guardian_links",
        ["student_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_guardian_links_verified_by"),
        "guardian_links",
        ["verified_by"],
        unique=False,
    )
    op.create_index(
        "uq_guardian_links_active_pair",
        "guardian_links",
        ["guardian_id", "student_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_table(
        "enrollments",
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("class_section_id", sa.BigInteger(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_exclusive", sa.Date(), nullable=False),
        sa.Column(
            "status", sa.String(length=16), server_default="active", nullable=False
        ),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'transferred', 'withdrawn', 'completed')",
            name=op.f("ck_enrollments_status_allowed"),
        ),
        sa.CheckConstraint(
            "start_date < end_exclusive", name=op.f("ck_enrollments_positive_interval")
        ),
        sa.ForeignKeyConstraint(
            ["class_section_id"],
            ["class_sections.id"],
            name=op.f("fk_enrollments_class_section_id_class_sections"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_enrollments_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["student_profiles.id"],
            name=op.f("fk_enrollments_student_id_student_profiles"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_enrollments")),
        sa.UniqueConstraint(
            "student_id",
            "class_section_id",
            "start_date",
            name=op.f("uq_enrollments_student_id"),
        ),
    )
    op.create_index(
        op.f("ix_enrollments_class_section_id"),
        "enrollments",
        ["class_section_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_enrollments_created_by"), "enrollments", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_enrollments_student_id"), "enrollments", ["student_id"], unique=False
    )
    op.create_table(
        "policy_subjects",
        sa.Column("grading_policy_id", sa.BigInteger(), nullable=False),
        sa.Column("curriculum_subject_id", sa.BigInteger(), nullable=False),
        sa.Column("coefficient", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column(
            "is_required", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "coefficient > 0 AND coefficient < 'Infinity'::numeric AND coefficient <> 'NaN'::numeric",
            name=op.f("ck_policy_subjects_positive_coefficient"),
        ),
        sa.ForeignKeyConstraint(
            ["curriculum_subject_id"],
            ["curriculum_subjects.id"],
            name=op.f("fk_policy_subjects_curriculum_subject_id_curriculum_subjects"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["grading_policy_id"],
            ["grading_policies.id"],
            name=op.f("fk_policy_subjects_grading_policy_id_grading_policies"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_policy_subjects")),
        sa.UniqueConstraint(
            "grading_policy_id",
            "curriculum_subject_id",
            name=op.f("uq_policy_subjects_grading_policy_id"),
        ),
    )
    op.create_index(
        op.f("ix_policy_subjects_curriculum_subject_id"),
        "policy_subjects",
        ["curriculum_subject_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_policy_subjects_grading_policy_id"),
        "policy_subjects",
        ["grading_policy_id"],
        unique=False,
    )
    op.create_table(
        "teaching_assignments",
        sa.Column("teacher_id", sa.BigInteger(), nullable=False),
        sa.Column("class_section_id", sa.BigInteger(), nullable=False),
        sa.Column("curriculum_subject_id", sa.BigInteger(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_exclusive", sa.Date(), nullable=False),
        sa.Column(
            "status", sa.String(length=16), server_default="active", nullable=False
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'ended')",
            name=op.f("ck_teaching_assignments_status_allowed"),
        ),
        sa.CheckConstraint(
            "start_date < end_exclusive",
            name=op.f("ck_teaching_assignments_positive_interval"),
        ),
        sa.ForeignKeyConstraint(
            ["class_section_id"],
            ["class_sections.id"],
            name=op.f("fk_teaching_assignments_class_section_id_class_sections"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["curriculum_subject_id"],
            ["curriculum_subjects.id"],
            name=op.f(
                "fk_teaching_assignments_curriculum_subject_id_curriculum_subjects"
            ),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["teacher_id"],
            ["teacher_profiles.id"],
            name=op.f("fk_teaching_assignments_teacher_id_teacher_profiles"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_teaching_assignments")),
    )
    op.create_index(
        op.f("ix_teaching_assignments_class_section_id"),
        "teaching_assignments",
        ["class_section_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_teaching_assignments_curriculum_subject_id"),
        "teaching_assignments",
        ["curriculum_subject_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_teaching_assignments_teacher_id"),
        "teaching_assignments",
        ["teacher_id"],
        unique=False,
    )
    op.create_table(
        "assessments",
        sa.Column("policy_subject_id", sa.BigInteger(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("name", sa.Unicode(length=150), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("max_score", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("weight", sa.Numeric(precision=7, scale=4), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "kind IN ('monthly_exam', 'semester_exam', 'quiz', 'final_project')",
            name=op.f("ck_assessments_kind_allowed"),
        ),
        sa.CheckConstraint(
            "max_score > 0 AND max_score < 'Infinity'::numeric AND max_score <> 'NaN'::numeric",
            name=op.f("ck_assessments_positive_maximum"),
        ),
        sa.CheckConstraint(
            "weight > 0 AND weight <= 100", name=op.f("ck_assessments_weight_range")
        ),
        sa.ForeignKeyConstraint(
            ["policy_subject_id"],
            ["policy_subjects.id"],
            name=op.f("fk_assessments_policy_subject_id_policy_subjects"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assessments")),
        sa.UniqueConstraint(
            "policy_subject_id", "code", name=op.f("uq_assessments_policy_subject_id")
        ),
    )
    op.create_index(
        op.f("ix_assessments_policy_subject_id"),
        "assessments",
        ["policy_subject_id"],
        unique=False,
    )
    op.create_table(
        "gradebooks",
        sa.Column("teaching_assignment_id", sa.BigInteger(), nullable=False),
        sa.Column("grading_policy_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "status", sa.String(length=16), server_default="draft", nullable=False
        ),
        sa.Column("submitted_by", sa.BigInteger(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", sa.BigInteger(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("return_reason", sa.String(length=500), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'submitted', 'returned', 'approved')",
            name=op.f("ck_gradebooks_status_allowed"),
        ),
        sa.ForeignKeyConstraint(
            ["grading_policy_id"],
            ["grading_policies.id"],
            name=op.f("fk_gradebooks_grading_policy_id_grading_policies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["users.id"],
            name=op.f("fk_gradebooks_reviewed_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by"],
            ["users.id"],
            name=op.f("fk_gradebooks_submitted_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["teaching_assignment_id"],
            ["teaching_assignments.id"],
            name=op.f("fk_gradebooks_teaching_assignment_id_teaching_assignments"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gradebooks")),
        sa.UniqueConstraint(
            "teaching_assignment_id",
            "grading_policy_id",
            name=op.f("uq_gradebooks_teaching_assignment_id"),
        ),
    )
    op.create_index(
        op.f("ix_gradebooks_grading_policy_id"),
        "gradebooks",
        ["grading_policy_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_gradebooks_reviewed_by"), "gradebooks", ["reviewed_by"], unique=False
    )
    op.create_index(
        op.f("ix_gradebooks_submitted_by"), "gradebooks", ["submitted_by"], unique=False
    )
    op.create_index(
        op.f("ix_gradebooks_teaching_assignment_id"),
        "gradebooks",
        ["teaching_assignment_id"],
        unique=False,
    )
    op.create_table(
        "timetable_slots",
        sa.Column("teaching_assignment_id", sa.BigInteger(), nullable=False),
        sa.Column("classroom_id", sa.BigInteger(), nullable=False),
        sa.Column("weekday", sa.SmallInteger(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_exclusive", sa.Date(), nullable=False),
        sa.Column(
            "status", sa.String(length=16), server_default="active", nullable=False
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'retired')",
            name=op.f("ck_timetable_slots_status_allowed"),
        ),
        sa.CheckConstraint(
            "start_date < end_exclusive",
            name=op.f("ck_timetable_slots_positive_interval"),
        ),
        sa.CheckConstraint(
            "start_time < end_time",
            name=op.f("ck_timetable_slots_positive_time_interval"),
        ),
        sa.CheckConstraint(
            "weekday BETWEEN 0 AND 6", name=op.f("ck_timetable_slots_weekday_range")
        ),
        sa.ForeignKeyConstraint(
            ["classroom_id"],
            ["classrooms.id"],
            name=op.f("fk_timetable_slots_classroom_id_classrooms"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["teaching_assignment_id"],
            ["teaching_assignments.id"],
            name=op.f("fk_timetable_slots_teaching_assignment_id_teaching_assignments"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_timetable_slots")),
    )
    op.create_index(
        op.f("ix_timetable_slots_classroom_id"),
        "timetable_slots",
        ["classroom_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_timetable_slots_teaching_assignment_id"),
        "timetable_slots",
        ["teaching_assignment_id"],
        unique=False,
    )
    op.create_table(
        "attendance_sessions",
        sa.Column("timetable_slot_id", sa.BigInteger(), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("scheduled_end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status", sa.String(length=16), server_default="draft", nullable=False
        ),
        sa.Column("submitted_by", sa.BigInteger(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'submitted', 'locked', 'cancelled')",
            name=op.f("ck_attendance_sessions_status_allowed"),
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by"],
            ["users.id"],
            name=op.f("fk_attendance_sessions_submitted_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["timetable_slot_id"],
            ["timetable_slots.id"],
            name=op.f("fk_attendance_sessions_timetable_slot_id_timetable_slots"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attendance_sessions")),
        sa.UniqueConstraint(
            "timetable_slot_id",
            "local_date",
            name=op.f("uq_attendance_sessions_timetable_slot_id"),
        ),
    )
    op.create_index(
        op.f("ix_attendance_sessions_submitted_by"),
        "attendance_sessions",
        ["submitted_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_attendance_sessions_timetable_slot_id"),
        "attendance_sessions",
        ["timetable_slot_id"],
        unique=False,
    )
    op.create_table(
        "student_scores",
        sa.Column("gradebook_id", sa.BigInteger(), nullable=False),
        sa.Column("assessment_id", sa.BigInteger(), nullable=False),
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("enrollment_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "status", sa.String(length=16), server_default="missing", nullable=False
        ),
        sa.Column("score", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("recorded_by", sa.BigInteger(), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "(status = 'recorded' AND score IS NOT NULL AND score >= 0 AND score < 'Infinity'::numeric AND score <> 'NaN'::numeric) OR (status <> 'recorded' AND score IS NULL)",
            name=op.f("ck_student_scores_score_state"),
        ),
        sa.CheckConstraint(
            "status IN ('recorded', 'missing', 'absent', 'exempt')",
            name=op.f("ck_student_scores_status_allowed"),
        ),
        sa.ForeignKeyConstraint(
            ["assessment_id"],
            ["assessments.id"],
            name=op.f("fk_student_scores_assessment_id_assessments"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["enrollment_id"],
            ["enrollments.id"],
            name=op.f("fk_student_scores_enrollment_id_enrollments"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["gradebook_id"],
            ["gradebooks.id"],
            name=op.f("fk_student_scores_gradebook_id_gradebooks"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"],
            ["users.id"],
            name=op.f("fk_student_scores_recorded_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["student_profiles.id"],
            name=op.f("fk_student_scores_student_id_student_profiles"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_student_scores")),
        sa.UniqueConstraint(
            "student_id", "assessment_id", name=op.f("uq_student_scores_student_id")
        ),
    )
    op.create_index(
        op.f("ix_student_scores_assessment_id"),
        "student_scores",
        ["assessment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_student_scores_enrollment_id"),
        "student_scores",
        ["enrollment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_student_scores_gradebook_id"),
        "student_scores",
        ["gradebook_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_student_scores_recorded_by"),
        "student_scores",
        ["recorded_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_student_scores_student_id"),
        "student_scores",
        ["student_id"],
        unique=False,
    )
    op.create_table(
        "attendance_records",
        sa.Column("attendance_session_id", sa.BigInteger(), nullable=False),
        sa.Column("enrollment_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "status", sa.String(length=16), server_default="unmarked", nullable=False
        ),
        sa.Column("remark", sa.Unicode(length=500), nullable=True),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "status IN ('unmarked', 'present', 'absent', 'late', 'excused')",
            name=op.f("ck_attendance_records_status_allowed"),
        ),
        sa.ForeignKeyConstraint(
            ["attendance_session_id"],
            ["attendance_sessions.id"],
            name=op.f(
                "fk_attendance_records_attendance_session_id_attendance_sessions"
            ),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["enrollment_id"],
            ["enrollments.id"],
            name=op.f("fk_attendance_records_enrollment_id_enrollments"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attendance_records")),
        sa.UniqueConstraint(
            "attendance_session_id",
            "enrollment_id",
            name=op.f("uq_attendance_records_attendance_session_id"),
        ),
    )
    op.create_index(
        op.f("ix_attendance_records_attendance_session_id"),
        "attendance_records",
        ["attendance_session_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_attendance_records_enrollment_id"),
        "attendance_records",
        ["enrollment_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_terms_grading_policy_id_grading_policies",
        "terms",
        "grading_policies",
        ["grading_policy_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.execute((Path(__file__).parents[1] / "sql" / "0001_guards.sql").read_text())
    op.execute((Path(__file__).parents[1] / "sql" / "0001_grants.sql").read_text())


def downgrade():
    # Never silently erase account, audit or academic history on rollback.
    op.execute((Path(__file__).parents[1] / "sql" / "0001_empty_guard.sql").read_text())
    op.drop_constraint(
        "fk_terms_grading_policy_id_grading_policies", "terms", type_="foreignkey"
    )
    # Generated table DDL reviewed; custom types materialized as SQL types.
    op.drop_index(
        op.f("ix_attendance_records_enrollment_id"), table_name="attendance_records"
    )
    op.drop_index(
        op.f("ix_attendance_records_attendance_session_id"),
        table_name="attendance_records",
    )
    op.drop_table("attendance_records")
    op.drop_index(op.f("ix_student_scores_student_id"), table_name="student_scores")
    op.drop_index(op.f("ix_student_scores_recorded_by"), table_name="student_scores")
    op.drop_index(op.f("ix_student_scores_gradebook_id"), table_name="student_scores")
    op.drop_index(op.f("ix_student_scores_enrollment_id"), table_name="student_scores")
    op.drop_index(op.f("ix_student_scores_assessment_id"), table_name="student_scores")
    op.drop_table("student_scores")
    op.drop_index(
        op.f("ix_attendance_sessions_timetable_slot_id"),
        table_name="attendance_sessions",
    )
    op.drop_index(
        op.f("ix_attendance_sessions_submitted_by"), table_name="attendance_sessions"
    )
    op.drop_table("attendance_sessions")
    op.drop_index(
        op.f("ix_timetable_slots_teaching_assignment_id"), table_name="timetable_slots"
    )
    op.drop_index(op.f("ix_timetable_slots_classroom_id"), table_name="timetable_slots")
    op.drop_table("timetable_slots")
    op.drop_index(op.f("ix_gradebooks_teaching_assignment_id"), table_name="gradebooks")
    op.drop_index(op.f("ix_gradebooks_submitted_by"), table_name="gradebooks")
    op.drop_index(op.f("ix_gradebooks_reviewed_by"), table_name="gradebooks")
    op.drop_index(op.f("ix_gradebooks_grading_policy_id"), table_name="gradebooks")
    op.drop_table("gradebooks")
    op.drop_index(op.f("ix_assessments_policy_subject_id"), table_name="assessments")
    op.drop_table("assessments")
    op.drop_index(
        op.f("ix_teaching_assignments_teacher_id"), table_name="teaching_assignments"
    )
    op.drop_index(
        op.f("ix_teaching_assignments_curriculum_subject_id"),
        table_name="teaching_assignments",
    )
    op.drop_index(
        op.f("ix_teaching_assignments_class_section_id"),
        table_name="teaching_assignments",
    )
    op.drop_table("teaching_assignments")
    op.drop_index(
        op.f("ix_policy_subjects_grading_policy_id"), table_name="policy_subjects"
    )
    op.drop_index(
        op.f("ix_policy_subjects_curriculum_subject_id"), table_name="policy_subjects"
    )
    op.drop_table("policy_subjects")
    op.drop_index(op.f("ix_enrollments_student_id"), table_name="enrollments")
    op.drop_index(op.f("ix_enrollments_created_by"), table_name="enrollments")
    op.drop_index(op.f("ix_enrollments_class_section_id"), table_name="enrollments")
    op.drop_table("enrollments")
    op.drop_index(
        "uq_guardian_links_active_pair",
        table_name="guardian_links",
        postgresql_where=sa.text("status = 'active'"),
    )
    op.drop_index(op.f("ix_guardian_links_verified_by"), table_name="guardian_links")
    op.drop_index(op.f("ix_guardian_links_student_id"), table_name="guardian_links")
    op.drop_index(op.f("ix_guardian_links_guardian_id"), table_name="guardian_links")
    op.drop_table("guardian_links")
    op.drop_index(op.f("ix_grading_policies_term_id"), table_name="grading_policies")
    op.drop_index(
        op.f("ix_grading_policies_approved_by"), table_name="grading_policies"
    )
    op.drop_table("grading_policies")
    op.drop_index(
        op.f("ix_curriculum_subjects_subject_id"), table_name="curriculum_subjects"
    )
    op.drop_index(
        op.f("ix_curriculum_subjects_curriculum_id"), table_name="curriculum_subjects"
    )
    op.drop_table("curriculum_subjects")
    op.drop_index(op.f("ix_class_sections_term_id"), table_name="class_sections")
    op.drop_index(
        op.f("ix_class_sections_homeroom_teacher_id"), table_name="class_sections"
    )
    op.drop_index(
        op.f("ix_class_sections_default_room_id"), table_name="class_sections"
    )
    op.drop_index(op.f("ix_class_sections_curriculum_id"), table_name="class_sections")
    op.drop_table("class_sections")
    op.drop_index(op.f("ix_terms_grading_policy_id"), table_name="terms")
    op.drop_index(op.f("ix_terms_academic_year_id"), table_name="terms")
    op.drop_table("terms")
    op.drop_index(op.f("ix_teacher_profiles_user_id"), table_name="teacher_profiles")
    op.drop_table("teacher_profiles")
    op.drop_index(op.f("ix_student_profiles_user_id"), table_name="student_profiles")
    op.drop_table("student_profiles")
    op.drop_index(op.f("ix_school_settings_updated_by"), table_name="school_settings")
    op.drop_table("school_settings")
    op.drop_index(op.f("ix_guardian_profiles_user_id"), table_name="guardian_profiles")
    op.drop_table("guardian_profiles")
    op.drop_index(op.f("ix_curricula_grade_level_id"), table_name="curricula")
    op.drop_table("curricula")
    op.drop_index(op.f("ix_audit_logs_request_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_actor_user_id"), table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_table("users")
    op.drop_table("subjects")
    op.drop_table("grade_levels")
    op.drop_table("course_programs")
    op.drop_table("classrooms")
    op.drop_index(
        "uq_academic_years_current",
        table_name="academic_years",
        postgresql_where=sa.text("is_current"),
    )
    op.drop_table("academic_years")
    for name in (
        "sms_serialize_write",
        "sms_preserve_row",
        "sms_stamp_version",
        "sms_identity_guard",
        "sms_guardian_guard",
        "sms_structure_guard",
        "sms_enrollment_guard",
        "sms_slot_guard",
        "sms_policy_guard",
        "sms_attendance_guard",
        "sms_score_guard",
    ):
        op.execute(sa.text(f"DROP FUNCTION {name}()"))
