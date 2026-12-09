"""Linked future timetable revisions and historical occurrence protection.

Revision ID: 0007
Revises: 0006
"""

from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None
ASSETS = Path(__file__).resolve().parents[1] / "sql"


def upgrade():
    op.execute("""DO $$ BEGIN
      LOCK TABLE timetable_slots IN ACCESS EXCLUSIVE MODE;
      IF EXISTS(SELECT 1 FROM timetable_slots s WHERE s.status='retired' AND
        (s.start_date <= (current_timestamp AT TIME ZONE 'Asia/Phnom_Penh')::date OR
         EXISTS(SELECT 1 FROM attendance_sessions a WHERE a.timetable_slot_id=s.id))) THEN
        RAISE EXCEPTION 'Legacy retired timetable has historical occurrences; reviewed repair required before migration';
      END IF;
    END $$""")
    op.add_column(
        "timetable_slots",
        sa.Column(
            "replaces_slot_id",
            sa.BigInteger(),
            sa.ForeignKey("timetable_slots.id", ondelete="RESTRICT"),
        ),
    )
    op.create_index(
        "ix_timetable_slots_replaces_slot_id",
        "timetable_slots",
        ["replaces_slot_id"],
        unique=True,
    )
    op.execute((ASSETS / "0007_schedule_guards.sql").read_text())


def downgrade():
    op.execute("""DO $$ BEGIN
      LOCK TABLE timetable_slots IN ACCESS EXCLUSIVE MODE;
      IF EXISTS(SELECT 1 FROM timetable_slots WHERE replaces_slot_id IS NOT NULL OR status='retired') THEN
        RAISE EXCEPTION 'Downgrade refuses timetable revision history; use reviewed forward repair';
      END IF;
    END $$""")
    op.execute("DROP TRIGGER b_schedule_attendance ON attendance_sessions")
    op.execute("DROP FUNCTION sms_retired_attendance_guard()")
    op.execute("DROP TRIGGER b_schedule_assignment ON teaching_assignments")
    op.execute("DROP FUNCTION sms_assignment_eligibility_guard()")
    # Restore the original immutable revision asset, never live application code.
    old = (
        (ASSETS / "0001_guards.sql")
        .read_text()
        .split("CREATE FUNCTION sms_slot_guard()", 1)[1]
        .split("CREATE FUNCTION sms_policy_guard()", 1)[0]
    )
    op.execute("CREATE OR REPLACE FUNCTION sms_slot_guard()" + old)
    op.drop_index("ix_timetable_slots_replaces_slot_id", table_name="timetable_slots")
    op.drop_column("timetable_slots", "replaces_slot_id")
