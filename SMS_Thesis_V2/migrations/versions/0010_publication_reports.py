"""Initial immutable publication snapshots and private reports.

Revision ID: 0010
Revises: 0009
"""

from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None
ASSETS = Path(__file__).resolve().parents[1] / "sql"


def upgrade():
    op.execute((ASSETS / "0010_publication_schema.sql").read_text())
    op.add_column("terms", sa.Column("current_publication_id", sa.BigInteger()))
    op.create_foreign_key(
        "fk_terms_current_publication_id_result_publications",
        "terms",
        "result_publications",
        ["current_publication_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_terms_current_publication_id", "terms", ["current_publication_id"]
    )
    op.execute((ASSETS / "0010_publication_guards.sql").read_text())


def downgrade():
    op.execute("""DO $$ BEGIN
      LOCK TABLE result_publications,term_results,term_result_subjects,terms IN ACCESS EXCLUSIVE MODE;
      IF EXISTS(SELECT 1 FROM result_publications) THEN
        RAISE EXCEPTION 'Downgrade refuses publication history; use forward repair';
      END IF;
    END $$""")
    op.execute("DROP TRIGGER c_publication_pointer ON terms")
    op.drop_column("terms", "current_publication_id")
    for name in ("term_result_subjects", "term_results", "result_publications"):
        op.drop_table(name)
    for name in (
        "sms_publication_guard",
        "sms_result_guard",
        "sms_publication_pointer",
        "sms_publication_commit",
    ):
        op.execute(f"DROP FUNCTION {name}()")
