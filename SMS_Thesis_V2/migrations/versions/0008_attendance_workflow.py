"""Attendance policy provenance and staged immutable amendments.

Revision ID: 0008
Revises: 0007
"""

from pathlib import Path

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None
ASSETS = Path(__file__).resolve().parents[1] / "sql"


def upgrade():
    op.add_column(
        "attendance_sessions",
        sa.Column(
            "grading_policy_id",
            sa.BigInteger(),
            sa.ForeignKey("grading_policies.id", ondelete="RESTRICT"),
        ),
    )
    op.create_index(
        "ix_attendance_sessions_grading_policy_id",
        "attendance_sessions",
        ["grading_policy_id"],
    )
    op.create_table(
        "correction_requests",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column(
            "term_id",
            sa.BigInteger(),
            sa.ForeignKey("terms.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("target_table", sa.String(32), nullable=False),
        sa.Column(
            "target_id",
            sa.BigInteger(),
            sa.ForeignKey("attendance_records.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "previous_correction_id",
            sa.BigInteger(),
            sa.ForeignKey("correction_requests.id", ondelete="RESTRICT"),
        ),
        sa.Column("expected_record_version", sa.Integer(), nullable=False),
        sa.Column("expected_session_version", sa.Integer(), nullable=False),
        sa.Column("old_data", postgresql.JSONB(), nullable=False),
        sa.Column("proposed_change", postgresql.JSONB(), nullable=False),
        sa.Column("reason", sa.Unicode(500), nullable=False),
        sa.Column("status", sa.String(16), server_default="pending", nullable=False),
        sa.Column(
            "initiator_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("initiator_auth_version", sa.Integer(), nullable=False),
        sa.Column(
            "reviewer_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "target_table IN ('attendance_records')", name="target_table_allowed"
        ),
        sa.CheckConstraint(
            "status IN ('pending','applied','rejected')", name="status_allowed"
        ),
        sa.CheckConstraint(
            "expected_record_version > 0 AND expected_session_version > 0 AND initiator_auth_version > 0",
            name="positive_versions",
        ),
        sa.CheckConstraint(
            "char_length(btrim(reason)) BETWEEN 10 AND 500", name="reason_length"
        ),
        sa.CheckConstraint(
            "expires_at > created_at AND expires_at <= created_at + interval '15 minutes'",
            name="expiry_bounds",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(old_data) = 'object' AND jsonb_typeof(proposed_change) = 'object' AND octet_length(old_data::text) <= 4096 AND octet_length(proposed_change::text) <= 4096",
            name="payload_bounds",
        ),
        sa.CheckConstraint(
            "(status = 'pending' AND reviewer_id IS NULL AND reviewed_at IS NULL) OR (status IN ('applied','rejected') AND reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL AND reviewed_at >= created_at)",
            name="review_state",
        ),
    )
    for name in (
        "term_id",
        "target_id",
        "previous_correction_id",
        "initiator_id",
        "reviewer_id",
    ):
        op.create_index(f"ix_correction_requests_{name}", "correction_requests", [name])
    op.execute((ASSETS / "0008_attendance_guards.sql").read_text())


def downgrade():
    op.execute("""DO $$ BEGIN
      LOCK TABLE correction_requests,attendance_sessions IN ACCESS EXCLUSIVE MODE;
      IF EXISTS(SELECT 1 FROM correction_requests) OR EXISTS(SELECT 1 FROM attendance_sessions WHERE grading_policy_id IS NOT NULL) THEN
        RAISE EXCEPTION 'Downgrade refuses attendance policy or correction history; use reviewed forward repair';
      END IF;
    END $$""")
    op.drop_table("correction_requests")
    op.execute("DROP FUNCTION sms_correction_guard()")
    op.execute("DROP TRIGGER b_attendance_policy ON terms")
    op.execute("DROP FUNCTION sms_attendance_policy_guard()")
    old = (
        (ASSETS / "0001_guards.sql")
        .read_text()
        .split("CREATE FUNCTION sms_attendance_guard()", 1)[1]
        .split("CREATE FUNCTION sms_score_guard()", 1)[0]
    )
    op.execute("CREATE OR REPLACE FUNCTION sms_attendance_guard()" + old)
    op.drop_index(
        "ix_attendance_sessions_grading_policy_id", table_name="attendance_sessions"
    )
    op.drop_column("attendance_sessions", "grading_policy_id")
