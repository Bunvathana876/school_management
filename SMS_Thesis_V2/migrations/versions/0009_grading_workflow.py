"""Grade review and typed immutable score amendments.

Revision ID: 0009
Revises: 0008
"""

from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None
ASSETS = Path(__file__).resolve().parents[1] / "sql"


def upgrade():
    op.alter_column("correction_requests", "target_id", nullable=True)
    op.alter_column("correction_requests", "expected_session_version", nullable=True)
    op.add_column(
        "correction_requests",
        sa.Column(
            "target_score_id",
            sa.BigInteger(),
            sa.ForeignKey("student_scores.id", ondelete="RESTRICT"),
        ),
    )
    op.add_column(
        "correction_requests", sa.Column("expected_gradebook_version", sa.Integer())
    )
    op.create_index(
        "ix_correction_requests_target_score_id",
        "correction_requests",
        ["target_score_id"],
    )
    op.drop_constraint(
        op.f("ck_correction_requests_target_table_allowed"),
        "correction_requests",
        type_="check",
    )
    op.drop_constraint(
        op.f("ck_correction_requests_positive_versions"),
        "correction_requests",
        type_="check",
    )
    op.create_check_constraint(
        "target_table_allowed",
        "correction_requests",
        "target_table IN ('attendance_records','student_scores')",
    )
    op.create_check_constraint(
        "positive_versions",
        "correction_requests",
        "expected_record_version > 0 AND coalesce(expected_session_version,1) > 0 AND coalesce(expected_gradebook_version,1) > 0 AND initiator_auth_version > 0",
    )
    op.create_check_constraint(
        "typed_target",
        "correction_requests",
        "(target_table = 'attendance_records' AND target_id IS NOT NULL AND target_score_id IS NULL AND expected_session_version IS NOT NULL AND expected_gradebook_version IS NULL) OR (target_table = 'student_scores' AND target_id IS NULL AND target_score_id IS NOT NULL AND expected_session_version IS NULL AND expected_gradebook_version IS NOT NULL)",
    )
    op.execute((ASSETS / "0009_grading_guards.sql").read_text())


def downgrade():
    op.execute("""DO $$ BEGIN
      LOCK TABLE correction_requests,gradebooks IN ACCESS EXCLUSIVE MODE;
      IF EXISTS(SELECT 1 FROM correction_requests WHERE target_table='student_scores') OR EXISTS(SELECT 1 FROM gradebooks WHERE reviewed_at IS NOT NULL OR status IN ('approved','returned')) THEN
        RAISE EXCEPTION 'Downgrade refuses score amendment or review history; use forward repair';
      END IF;
    END $$""")
    op.execute("DROP TRIGGER c_grade_correction ON correction_requests")
    op.execute("DROP FUNCTION sms_grade_correction_guard()")
    op.execute("DROP TRIGGER c_grade_policy ON terms")
    op.execute("DROP FUNCTION sms_grade_policy_guard()")
    for file, name in (
        ("0001_guards.sql", "sms_score_guard"),
        ("0008_attendance_guards.sql", "sms_correction_guard"),
    ):
        definition = (
            (ASSETS / file)
            .read_text()
            .split(f"CREATE FUNCTION {name}()", 1)[1]
            .split("END $$;", 1)[0]
        )
        op.execute(f"CREATE OR REPLACE FUNCTION {name}()" + definition + "END $$;")
    op.drop_constraint(
        op.f("ck_correction_requests_typed_target"),
        "correction_requests",
        type_="check",
    )
    op.drop_constraint(
        op.f("ck_correction_requests_target_table_allowed"),
        "correction_requests",
        type_="check",
    )
    op.drop_constraint(
        op.f("ck_correction_requests_positive_versions"),
        "correction_requests",
        type_="check",
    )
    op.create_check_constraint(
        "target_table_allowed",
        "correction_requests",
        "target_table IN ('attendance_records')",
    )
    op.create_check_constraint(
        "positive_versions",
        "correction_requests",
        "expected_record_version > 0 AND expected_session_version > 0 AND initiator_auth_version > 0",
    )
    op.drop_index(
        "ix_correction_requests_target_score_id", table_name="correction_requests"
    )
    op.drop_column("correction_requests", "target_score_id")
    op.drop_column("correction_requests", "expected_gradebook_version")
    op.alter_column("correction_requests", "target_id", nullable=False)
    op.alter_column("correction_requests", "expected_session_version", nullable=False)
