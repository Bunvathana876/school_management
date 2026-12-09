"""Stage 3A revocable sessions and security-event lookup index.

Revision ID: 0002
Revises: 0001
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("token_digest", sa.String(64), nullable=False),
        sa.Column("phase", sa.String(24), nullable=False),
        sa.Column("auth_version", sa.Integer(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("password_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("mfa_verified_at", sa.DateTime(timezone=True)),
        sa.Column("ua_fingerprint", sa.String(64), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("step_up_verified_at", sa.DateTime(timezone=True)),
        sa.Column("step_up_action_digest", sa.String(64)),
        sa.Column("pending_action_digest", sa.String(64)),
        sa.Column("confirmation_endpoint", sa.String(128)),
        sa.Column("confirmation_view_args", postgresql.JSONB()),
        sa.Column("challenge_expires_at", sa.DateTime(timezone=True)),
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
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("token_digest"),
        sa.CheckConstraint(
            "phase IN ('pending_password','pending_mfa','full')", name="phase_allowed"
        ),
        sa.CheckConstraint(
            "token_digest ~ '^[0-9a-f]{64}$' AND ua_fingerprint ~ '^[0-9a-f]{64}$'",
            name="digest_format",
        ),
        sa.CheckConstraint(
            "auth_version > 0 AND version > 0", name="positive_versions"
        ),
        sa.CheckConstraint(
            "password_verified_at <= issued_at AND issued_at <= last_seen_at AND last_seen_at < absolute_expires_at AND absolute_expires_at <= password_verified_at + interval '8 hours'",
            name="time_bounds",
        ),
        sa.CheckConstraint(
            "mfa_verified_at IS NULL OR (mfa_verified_at >= password_verified_at AND mfa_verified_at < absolute_expires_at)",
            name="mfa_time",
        ),
        sa.CheckConstraint(
            "(step_up_verified_at IS NULL) = (step_up_action_digest IS NULL)",
            name="step_up_pair",
        ),
        sa.CheckConstraint(
            "step_up_verified_at IS NULL OR (step_up_verified_at >= issued_at AND step_up_verified_at < absolute_expires_at AND step_up_action_digest ~ '^[0-9a-f]{64}$')",
            name="step_up_time",
        ),
        sa.CheckConstraint(
            "(pending_action_digest IS NULL AND confirmation_endpoint IS NULL AND confirmation_view_args IS NULL AND challenge_expires_at IS NULL) OR (pending_action_digest IS NOT NULL AND pending_action_digest ~ '^[0-9a-f]{64}$' AND confirmation_endpoint IS NOT NULL AND confirmation_view_args IS NOT NULL AND jsonb_typeof(confirmation_view_args) = 'object' AND challenge_expires_at IS NOT NULL)",
            name="challenge_complete",
        ),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index(
        "ix_audit_logs_security_window", "audit_logs", ["action", "created_at"]
    )
    op.execute("""
        CREATE TRIGGER a_serialize BEFORE INSERT OR UPDATE OR DELETE ON auth_sessions FOR EACH STATEMENT EXECUTE FUNCTION sms_serialize_write();
        CREATE TRIGGER z_version BEFORE UPDATE ON auth_sessions FOR EACH ROW EXECUTE FUNCTION sms_stamp_version();
        CREATE TRIGGER no_delete BEFORE DELETE ON auth_sessions FOR EACH ROW EXECUTE FUNCTION sms_preserve_row();
        CREATE FUNCTION sms_session_history_guard() RETURNS trigger LANGUAGE plpgsql
        SET search_path = pg_catalog, public AS $$
        BEGIN
            IF OLD.revoked_at IS NOT NULL OR
               (NEW.user_id, NEW.token_digest, NEW.auth_version, NEW.issued_at, NEW.password_verified_at, NEW.absolute_expires_at, NEW.ua_fingerprint, NEW.phase)
               IS DISTINCT FROM (OLD.user_id, OLD.token_digest, OLD.auth_version, OLD.issued_at, OLD.password_verified_at, OLD.absolute_expires_at, OLD.ua_fingerprint, OLD.phase)
               OR NEW.last_seen_at < OLD.last_seen_at THEN
                RAISE EXCEPTION 'Session identity cannot change or revive; revoke and rotate instead' USING ERRCODE='23514';
            END IF;
            RETURN NEW;
        END $$;
        CREATE FUNCTION sms_auth_version_guard() RETURNS trigger LANGUAGE plpgsql
        SET search_path = pg_catalog, public AS $$
        BEGIN
            IF (NEW.must_change_password, NEW.mfa_enabled, NEW.encrypted_mfa_secret, NEW.mfa_key_version)
               IS DISTINCT FROM (OLD.must_change_password, OLD.mfa_enabled, OLD.encrypted_mfa_secret, OLD.mfa_key_version) THEN
                NEW.auth_version := greatest(NEW.auth_version, OLD.auth_version + 1);
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER identity_auth_version BEFORE UPDATE ON users FOR EACH ROW EXECUTE FUNCTION sms_auth_version_guard();
        REVOKE ALL ON FUNCTION sms_auth_version_guard() FROM PUBLIC, sms_app_user;
        CREATE TRIGGER session_history BEFORE UPDATE ON auth_sessions FOR EACH ROW EXECUTE FUNCTION sms_session_history_guard();
        REVOKE ALL ON FUNCTION sms_session_history_guard() FROM PUBLIC, sms_app_user;
        REVOKE ALL ON TABLE auth_sessions FROM PUBLIC, sms_app_user;
        GRANT SELECT, INSERT, UPDATE ON TABLE auth_sessions TO sms_app_user;
        GRANT USAGE, SELECT ON SEQUENCE auth_sessions_id_seq TO sms_app_user;
    """)


def downgrade():
    op.execute("""DO $$ BEGIN
        LOCK TABLE auth_sessions IN ACCESS EXCLUSIVE MODE;
        IF EXISTS (SELECT 1 FROM auth_sessions) THEN
            RAISE EXCEPTION 'Downgrade refuses populated sessions; use a reviewed forward repair';
        END IF;
    END $$""")
    op.execute("DROP TRIGGER identity_auth_version ON users")
    op.execute("DROP FUNCTION sms_auth_version_guard()")
    op.drop_table("auth_sessions")
    op.execute("DROP FUNCTION sms_session_history_guard()")
    op.drop_index("ix_audit_logs_security_window", table_name="audit_logs")
