"""Stage 4 one-use credentials and immutable administrative proposals.

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "activation_tokens",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column(
            "user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("purpose", sa.String(16), nullable=False),
        sa.Column("token_digest", sa.String(64), nullable=False, unique=True),
        sa.Column("credential_fingerprint", sa.String(64), nullable=False, unique=True),
        sa.Column("auth_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("purpose IN ('activate', 'reset')", name="purpose_allowed"),
        sa.CheckConstraint(
            "token_digest ~ '^[0-9a-f]{64}$' AND credential_fingerprint ~ '^[0-9a-f]{64}$' AND auth_version > 0",
            name="credential_shape",
        ),
        sa.CheckConstraint(
            "created_at < expires_at AND expires_at <= created_at + interval '24 hours'",
            name="expiry_bounds",
        ),
        sa.CheckConstraint(
            "consumed_at IS NULL OR (consumed_at >= created_at AND consumed_at < expires_at)",
            name="consumption_bounds",
        ),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at", name="revocation_bounds"
        ),
    )
    for column in ("user_id", "created_by"):
        op.create_index(f"ix_activation_tokens_{column}", "activation_tokens", [column])
    op.create_table(
        "admin_actions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column(
            "actor_user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("actor_auth_version", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column(
            "target_user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
        ),
        sa.Column("expected_version", sa.Integer()),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("executed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "kind IN ('create_user', 'update_user', 'reset_password')",
            name="kind_allowed",
        ),
        sa.CheckConstraint(
            "actor_auth_version > 0 AND jsonb_typeof(payload) = 'object'",
            name="proposal_shape",
        ),
        sa.CheckConstraint(
            "(kind = 'create_user' AND target_user_id IS NULL AND expected_version IS NULL) OR (kind <> 'create_user' AND target_user_id IS NOT NULL AND expected_version IS NOT NULL AND expected_version > 0)",
            name="target_complete",
        ),
        sa.CheckConstraint(
            "created_at < expires_at AND expires_at <= created_at + interval '10 minutes'",
            name="expiry_bounds",
        ),
        sa.CheckConstraint(
            "executed_at IS NULL OR (executed_at >= created_at AND executed_at < expires_at)",
            name="execution_bounds",
        ),
    )
    for column in ("actor_user_id", "target_user_id"):
        op.create_index(f"ix_admin_actions_{column}", "admin_actions", [column])
    op.execute("""
      CREATE FUNCTION sms_credential_history_guard() RETURNS trigger LANGUAGE plpgsql
      SET search_path = pg_catalog, public AS $$ BEGIN
        IF (to_jsonb(NEW) - 'consumed_at' - 'revoked_at') IS DISTINCT FROM
           (to_jsonb(OLD) - 'consumed_at' - 'revoked_at') OR
           (OLD.consumed_at IS NOT NULL AND NEW.consumed_at IS DISTINCT FROM OLD.consumed_at) OR
           (OLD.revoked_at IS NOT NULL AND NEW.revoked_at IS DISTINCT FROM OLD.revoked_at) OR
           (OLD.revoked_at IS NOT NULL AND NEW.consumed_at IS DISTINCT FROM OLD.consumed_at) THEN
          RAISE EXCEPTION 'Credential history cannot be changed or revived' USING ERRCODE='23514';
        END IF;
        RETURN NEW;
      END $$;
      CREATE FUNCTION sms_admin_action_guard() RETURNS trigger LANGUAGE plpgsql
      SET search_path = pg_catalog, public AS $$ BEGIN
        IF OLD.executed_at IS NOT NULL OR NEW.executed_at IS NULL OR
           (to_jsonb(NEW) - 'executed_at') IS DISTINCT FROM (to_jsonb(OLD) - 'executed_at') THEN
          RAISE EXCEPTION 'Administrative proposal is immutable and executes once' USING ERRCODE='23514';
        END IF;
        RETURN NEW;
      END $$;
      REVOKE ALL ON FUNCTION sms_credential_history_guard(), sms_admin_action_guard() FROM PUBLIC, sms_app_user;
      CREATE TRIGGER credential_history BEFORE UPDATE ON activation_tokens FOR EACH ROW EXECUTE FUNCTION sms_credential_history_guard();
      CREATE TRIGGER action_history BEFORE UPDATE ON admin_actions FOR EACH ROW EXECUTE FUNCTION sms_admin_action_guard();
    """)
    for table in ("activation_tokens", "admin_actions"):
        op.execute(
            f"CREATE TRIGGER a_serialize BEFORE INSERT OR UPDATE OR DELETE ON {table} FOR EACH STATEMENT EXECUTE FUNCTION sms_serialize_write()"
        )
        op.execute(
            f"CREATE TRIGGER no_delete BEFORE DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION sms_preserve_row()"
        )
        op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC, sms_app_user")
        op.execute(f"GRANT SELECT, INSERT, UPDATE ON TABLE {table} TO sms_app_user")
        op.execute(f"GRANT USAGE, SELECT ON SEQUENCE {table}_id_seq TO sms_app_user")


def downgrade():
    op.execute("""DO $$ BEGIN
      LOCK TABLE activation_tokens, admin_actions IN ACCESS EXCLUSIVE MODE;
      IF EXISTS (SELECT 1 FROM activation_tokens) OR EXISTS (SELECT 1 FROM admin_actions) THEN
        RAISE EXCEPTION 'Downgrade refuses populated administration history; use a reviewed forward repair';
      END IF;
    END $$""")
    op.drop_table("admin_actions")
    op.drop_table("activation_tokens")
    op.execute("DROP FUNCTION sms_admin_action_guard()")
    op.execute("DROP FUNCTION sms_credential_history_guard()")
