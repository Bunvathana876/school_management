"""Bounded CSV previews and optional school-profile contact fields.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("student_profiles", sa.Column("phone", sa.String(32)))
    op.add_column("student_profiles", sa.Column("email", sa.String(254)))
    op.add_column("teacher_profiles", sa.Column("gender", sa.String(24)))
    op.create_table(
        "import_jobs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column(
            "actor_user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("actor_auth_version", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("input_digest", sa.String(64), nullable=False),
        sa.Column("payload_digest", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("result", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("committed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "kind IN ('students', 'teachers', 'parent_links')", name="kind_allowed"
        ),
        sa.CheckConstraint(
            "status IN ('preview', 'committed', 'expired')", name="status_allowed"
        ),
        sa.CheckConstraint(
            "actor_auth_version > 0 AND row_count BETWEEN 1 AND 200 AND input_digest ~ '^[0-9a-f]{64}$' AND payload_digest ~ '^[0-9a-f]{64}$'",
            name="import_shape",
        ),
        sa.CheckConstraint(
            "created_at < expires_at AND expires_at <= created_at + interval '15 minutes'",
            name="expiry_bounds",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(payload) = 'object' AND octet_length(payload::text) <= 524288 AND jsonb_typeof(result) = 'array' AND octet_length(result::text) <= 65536",
            name="payload_bounds",
        ),
        sa.CheckConstraint(
            "(status = 'preview' AND payload <> '{}'::jsonb AND result = '[]'::jsonb AND committed_at IS NULL) OR "
            "(status = 'committed' AND payload = '{}'::jsonb AND jsonb_array_length(result) = row_count AND committed_at IS NOT NULL AND committed_at >= created_at AND committed_at < expires_at) OR "
            "(status = 'expired' AND payload = '{}'::jsonb AND result = '[]'::jsonb AND committed_at IS NULL)",
            name="lifecycle",
        ),
    )
    op.create_index("ix_import_jobs_actor_user_id", "import_jobs", ["actor_user_id"])
    op.execute("""
      CREATE FUNCTION sms_import_guard() RETURNS trigger LANGUAGE plpgsql
      SET search_path=pg_catalog,public AS $$ BEGIN
        IF TG_OP='INSERT' THEN
          IF NEW.status<>'preview' OR NOT EXISTS(SELECT 1 FROM users WHERE id=NEW.actor_user_id
            AND role='academic_admin' AND is_active AND deleted_at IS NULL AND auth_version=NEW.actor_auth_version) THEN
            RAISE EXCEPTION 'Import requires active academic creator and preview state' USING ERRCODE='23514';
          END IF;
        ELSE
          IF OLD.status<>'preview' OR NEW.status NOT IN ('committed','expired') OR
             (to_jsonb(NEW)-'status'-'payload'-'result'-'committed_at') IS DISTINCT FROM
             (to_jsonb(OLD)-'status'-'payload'-'result'-'committed_at') THEN
            RAISE EXCEPTION 'Import proposal and completed history are immutable' USING ERRCODE='23514';
          END IF;
          IF NEW.status='committed' AND NOT EXISTS(SELECT 1 FROM users WHERE id=NEW.actor_user_id
            AND role='academic_admin' AND is_active AND deleted_at IS NULL AND auth_version=NEW.actor_auth_version) THEN
            RAISE EXCEPTION 'Import creator is no longer eligible' USING ERRCODE='23514';
          END IF;
        END IF;
        RETURN NEW;
      END $$;
      REVOKE ALL ON FUNCTION sms_import_guard() FROM PUBLIC,sms_app_user;
      CREATE TRIGGER a_serialize BEFORE INSERT OR UPDATE OR DELETE ON import_jobs FOR EACH STATEMENT EXECUTE FUNCTION sms_serialize_write();
      CREATE TRIGGER b_import BEFORE INSERT OR UPDATE ON import_jobs FOR EACH ROW EXECUTE FUNCTION sms_import_guard();
      CREATE TRIGGER no_delete BEFORE DELETE ON import_jobs FOR EACH ROW EXECUTE FUNCTION sms_preserve_row();
      GRANT SELECT, INSERT, UPDATE ON import_jobs TO sms_app_user;
      GRANT USAGE, SELECT ON SEQUENCE import_jobs_id_seq TO sms_app_user;
    """)


def downgrade():
    op.execute("""DO $$ BEGIN
      LOCK TABLE import_jobs,student_profiles,teacher_profiles IN ACCESS EXCLUSIVE MODE;
      IF EXISTS(SELECT 1 FROM import_jobs) OR EXISTS(SELECT 1 FROM student_profiles WHERE phone IS NOT NULL OR email IS NOT NULL)
        OR EXISTS(SELECT 1 FROM teacher_profiles WHERE gender IS NOT NULL) THEN
        RAISE EXCEPTION 'Downgrade refuses populated import/contact history; use reviewed forward repair';
      END IF;
    END $$""")
    op.drop_table("import_jobs")
    op.execute("DROP FUNCTION sms_import_guard()")
    op.drop_column("teacher_profiles", "gender")
    op.drop_column("student_profiles", "email")
    op.drop_column("student_profiles", "phone")
