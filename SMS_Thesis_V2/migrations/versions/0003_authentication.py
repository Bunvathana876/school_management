"""Stage 3B encrypted MFA state, shared throttles and login namespace.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint(op.f("ck_users_mfa_not_provisioned"), "users", type_="check")
    op.create_check_constraint(
        "mfa_state",
        "users",
        "(NOT mfa_enabled AND encrypted_mfa_secret IS NULL AND mfa_key_version IS NULL AND mfa_last_accepted_step IS NULL) OR (mfa_enabled AND encrypted_mfa_secret IS NOT NULL AND octet_length(encrypted_mfa_secret) >= 100 AND mfa_key_version IS NOT NULL AND mfa_key_version ~ '^[A-Za-z0-9_-]{1,64}$' AND mfa_last_accepted_step IS NOT NULL AND mfa_last_accepted_step >= 0)",
    )
    op.add_column(
        "auth_sessions", sa.Column("pending_encrypted_secret", sa.LargeBinary())
    )
    op.add_column("auth_sessions", sa.Column("pending_key_version", sa.String(64)))
    op.add_column(
        "auth_sessions", sa.Column("enrollment_expires_at", sa.DateTime(timezone=True))
    )
    op.create_check_constraint(
        "enrollment_complete",
        "auth_sessions",
        "(pending_encrypted_secret IS NULL AND pending_key_version IS NULL AND enrollment_expires_at IS NULL) OR (pending_encrypted_secret IS NOT NULL AND octet_length(pending_encrypted_secret) >= 100 AND pending_key_version IS NOT NULL AND pending_key_version ~ '^[A-Za-z0-9_-]{1,64}$' AND enrollment_expires_at IS NOT NULL AND phase = 'pending_mfa' AND enrollment_expires_at <= absolute_expires_at)",
    )
    op.create_table(
        "auth_throttles",
        sa.Column("bucket", sa.String(64), primary_key=True),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.CheckConstraint("bucket ~ '^[0-9a-f]{64}$'", name="bucket_format"),
        sa.CheckConstraint("attempts BETWEEN 1 AND 30", name="attempt_bounds"),
    )
    op.execute("""
        LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE;
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM users a JOIN users b ON a.id <> b.id AND a.login_normalized = lower(b.user_code)) THEN
            RAISE EXCEPTION 'Ambiguous login namespace; resolve account identifiers before upgrade';
          END IF;
        END $$;
        CREATE FUNCTION sms_login_namespace_guard() RETURNS trigger LANGUAGE plpgsql
        SET search_path = pg_catalog, public AS $$ BEGIN
          IF EXISTS (SELECT 1 FROM users u WHERE u.id <> NEW.id AND
             (u.login_normalized = lower(NEW.user_code) OR lower(u.user_code) = NEW.login_normalized)) THEN
            RAISE EXCEPTION 'Login identifiers must be unambiguous' USING ERRCODE='23505';
          END IF;
          IF TG_OP = 'UPDATE' AND (NEW.user_code, NEW.login_normalized)
             IS DISTINCT FROM (OLD.user_code, OLD.login_normalized) THEN
            NEW.auth_version := greatest(NEW.auth_version, OLD.auth_version + 1);
          END IF;
          IF TG_OP = 'UPDATE' AND NEW.encrypted_mfa_secret IS NOT DISTINCT FROM OLD.encrypted_mfa_secret
             AND OLD.mfa_last_accepted_step IS NOT NULL AND
             (NEW.mfa_last_accepted_step IS NULL OR NEW.mfa_last_accepted_step < OLD.mfa_last_accepted_step) THEN
            RAISE EXCEPTION 'Accepted MFA step cannot move backwards' USING ERRCODE='23514';
          END IF;
          RETURN NEW;
        END $$;
        CREATE TRIGGER login_namespace BEFORE INSERT OR UPDATE ON users FOR EACH ROW EXECUTE FUNCTION sms_login_namespace_guard();
        REVOKE ALL ON FUNCTION sms_login_namespace_guard() FROM PUBLIC, sms_app_user;
        CREATE TRIGGER a_serialize BEFORE INSERT OR UPDATE OR DELETE ON auth_throttles FOR EACH STATEMENT EXECUTE FUNCTION sms_serialize_write();
        REVOKE ALL ON TABLE auth_throttles FROM PUBLIC, sms_app_user;
        GRANT SELECT, INSERT, UPDATE ON TABLE auth_throttles TO sms_app_user;
    """)


def downgrade():
    op.execute("""DO $$ BEGIN
      LOCK TABLE users, auth_sessions, auth_throttles IN ACCESS EXCLUSIVE MODE;
      IF EXISTS (SELECT 1 FROM users WHERE mfa_enabled) OR
         EXISTS (SELECT 1 FROM auth_sessions WHERE pending_encrypted_secret IS NOT NULL) OR
         EXISTS (SELECT 1 FROM auth_throttles) THEN
        RAISE EXCEPTION 'Downgrade refuses populated authentication state; use a reviewed forward repair';
      END IF;
    END $$""")
    op.execute("DROP TRIGGER login_namespace ON users")
    op.execute("DROP FUNCTION sms_login_namespace_guard()")
    op.drop_table("auth_throttles")
    op.drop_constraint(
        op.f("ck_auth_sessions_enrollment_complete"), "auth_sessions", type_="check"
    )
    for column in (
        "pending_encrypted_secret",
        "pending_key_version",
        "enrollment_expires_at",
    ):
        op.drop_column("auth_sessions", column)
    op.drop_constraint(op.f("ck_users_mfa_state"), "users", type_="check")
    op.create_check_constraint(
        "mfa_not_provisioned",
        "users",
        "NOT mfa_enabled AND encrypted_mfa_secret IS NULL AND mfa_key_version IS NULL AND mfa_last_accepted_step IS NULL",
    )
