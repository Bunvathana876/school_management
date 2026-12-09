"""Login accounts only. School identity lives in independent profiles."""

import unicodedata

from flask_login import UserMixin
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import validates
from werkzeug.security import check_password_hash, generate_password_hash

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


class User(UserMixin, Identity, Mutable, SoftRemoval, db.Model):
    __tablename__ = "users"
    # Override UserMixin.is_active with a mapped column.
    is_active = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )
    user_code = db.Column(db.String(40), nullable=False, unique=True)
    login_normalized = db.Column(db.String(254), nullable=False, unique=True)
    role = db.Column(db.String(24), nullable=False)
    password_hash = db.Column(db.String(512), nullable=False)
    must_change_password = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )
    failed_login_attempts = db.Column(
        db.Integer, nullable=False, default=0, server_default="0"
    )
    locked_until = db.Column(UTCDateTime())
    auth_version = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    encrypted_mfa_secret = db.Column(db.LargeBinary)
    mfa_key_version = db.Column(db.String(64))
    mfa_enabled = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    mfa_last_accepted_step = db.Column(db.BigInteger)
    __table_args__ = (
        choices(
            "role", ("super_admin", "academic_admin", "teacher", "student", "parent")
        ),
        soft_removal_check(),
        db.CheckConstraint(
            "user_code ~ '^[A-Z0-9][A-Z0-9-]{0,39}$'", name="code_format"
        ),
        db.CheckConstraint(
            "login_normalized <> '' AND login_normalized = lower(btrim(login_normalized))",
            name="normalized_login",
        ),
        db.CheckConstraint(
            "failed_login_attempts >= 0 AND auth_version > 0", name="auth_counters"
        ),
        db.CheckConstraint(
            "(NOT mfa_enabled AND encrypted_mfa_secret IS NULL AND mfa_key_version IS NULL AND mfa_last_accepted_step IS NULL) OR (mfa_enabled AND encrypted_mfa_secret IS NOT NULL AND octet_length(encrypted_mfa_secret) >= 100 AND mfa_key_version IS NOT NULL AND mfa_key_version ~ '^[A-Za-z0-9_-]{1,64}$' AND mfa_last_accepted_step IS NOT NULL AND mfa_last_accepted_step >= 0)",
            name="mfa_state",
        ),
    )

    @validates("login_normalized")
    def normalize_login(self, _key, value):
        return unicodedata.normalize("NFKC", value).strip().casefold()

    def set_password(self, password):
        if not isinstance(password, str) or not 15 <= len(password) <= 256:
            raise ValueError("Password must contain 15 to 256 characters")
        self.password_hash = generate_password_hash(password, method="scrypt:32768:8:1")

    def check_password(self, password):
        if (
            not isinstance(password, str)
            or not 1 <= len(password) <= 256
            or not self.password_hash
        ):
            return False
        try:
            return check_password_hash(self.password_hash, password)
        except (ValueError, TypeError):
            return False


class AuthSession(Identity, Mutable, db.Model):
    """Server authority; the browser carries only a random token, never proof."""

    __tablename__ = "auth_sessions"
    user_id = fk("users.id")
    token_digest = db.Column(db.String(64), nullable=False, unique=True)
    phase = db.Column(db.String(24), nullable=False)
    auth_version = db.Column(db.Integer, nullable=False)
    issued_at = db.Column(UTCDateTime(), nullable=False)
    password_verified_at = db.Column(UTCDateTime(), nullable=False)
    last_seen_at = db.Column(UTCDateTime(), nullable=False)
    absolute_expires_at = db.Column(UTCDateTime(), nullable=False)
    mfa_verified_at = db.Column(UTCDateTime())
    ua_fingerprint = db.Column(db.String(64), nullable=False)
    revoked_at = db.Column(UTCDateTime())
    step_up_verified_at = db.Column(UTCDateTime())
    step_up_action_digest = db.Column(db.String(64))
    pending_action_digest = db.Column(db.String(64))
    confirmation_endpoint = db.Column(db.String(128))
    confirmation_view_args = db.Column(JSONB(none_as_null=True))
    challenge_expires_at = db.Column(UTCDateTime())
    pending_encrypted_secret = db.Column(db.LargeBinary)
    pending_key_version = db.Column(db.String(64))
    enrollment_expires_at = db.Column(UTCDateTime())
    __table_args__ = (
        db.CheckConstraint(
            "(pending_encrypted_secret IS NULL AND pending_key_version IS NULL AND enrollment_expires_at IS NULL) OR (pending_encrypted_secret IS NOT NULL AND octet_length(pending_encrypted_secret) >= 100 AND pending_key_version IS NOT NULL AND pending_key_version ~ '^[A-Za-z0-9_-]{1,64}$' AND enrollment_expires_at IS NOT NULL AND phase = 'pending_mfa' AND enrollment_expires_at <= absolute_expires_at)",
            name="enrollment_complete",
        ),
        choices("phase", ("pending_password", "pending_mfa", "full")),
        db.CheckConstraint(
            "token_digest ~ '^[0-9a-f]{64}$' AND ua_fingerprint ~ '^[0-9a-f]{64}$'",
            name="digest_format",
        ),
        db.CheckConstraint(
            "auth_version > 0 AND version > 0", name="positive_versions"
        ),
        db.CheckConstraint(
            "password_verified_at <= issued_at AND issued_at <= last_seen_at AND last_seen_at < absolute_expires_at AND absolute_expires_at <= password_verified_at + interval '8 hours'",
            name="time_bounds",
        ),
        db.CheckConstraint(
            "mfa_verified_at IS NULL OR (mfa_verified_at >= password_verified_at AND mfa_verified_at < absolute_expires_at)",
            name="mfa_time",
        ),
        db.CheckConstraint(
            "(step_up_verified_at IS NULL) = (step_up_action_digest IS NULL)",
            name="step_up_pair",
        ),
        db.CheckConstraint(
            "step_up_verified_at IS NULL OR (step_up_verified_at >= issued_at AND step_up_verified_at < absolute_expires_at AND step_up_action_digest ~ '^[0-9a-f]{64}$')",
            name="step_up_time",
        ),
        db.CheckConstraint(
            "(pending_action_digest IS NULL AND confirmation_endpoint IS NULL AND confirmation_view_args IS NULL AND challenge_expires_at IS NULL) OR (pending_action_digest IS NOT NULL AND pending_action_digest ~ '^[0-9a-f]{64}$' AND confirmation_endpoint IS NOT NULL AND confirmation_view_args IS NOT NULL AND jsonb_typeof(confirmation_view_args) = 'object' AND challenge_expires_at IS NOT NULL)",
            name="challenge_complete",
        ),
    )


class AuthThrottle(db.Model):
    """Shared bounded counters; stores purpose-separated HMACs, never logins."""

    __tablename__ = "auth_throttles"
    bucket = db.Column(db.String(64), primary_key=True)
    window_started_at = db.Column(UTCDateTime(), nullable=False)
    attempts = db.Column(db.Integer, nullable=False)
    __table_args__ = (
        db.CheckConstraint("bucket ~ '^[0-9a-f]{64}$'", name="bucket_format"),
        db.CheckConstraint("attempts BETWEEN 1 AND 30", name="attempt_bounds"),
    )


class ActivationToken(Identity, db.Model):
    """One-use temporary password; only digests persist, including after use."""

    __tablename__ = "activation_tokens"
    user_id = fk("users.id")
    created_by = fk("users.id")
    purpose = db.Column(db.String(16), nullable=False)
    token_digest = db.Column(db.String(64), nullable=False, unique=True)
    credential_fingerprint = db.Column(db.String(64), nullable=False, unique=True)
    auth_version = db.Column(db.Integer, nullable=False)
    created_at = db.Column(UTCDateTime(), nullable=False)
    expires_at = db.Column(UTCDateTime(), nullable=False)
    consumed_at = db.Column(UTCDateTime())
    revoked_at = db.Column(UTCDateTime())
    __table_args__ = (
        choices("purpose", ("activate", "reset")),
        db.CheckConstraint(
            "token_digest ~ '^[0-9a-f]{64}$' AND credential_fingerprint ~ '^[0-9a-f]{64}$' AND auth_version > 0",
            name="credential_shape",
        ),
        db.CheckConstraint(
            "created_at < expires_at AND expires_at <= created_at + interval '24 hours'",
            name="expiry_bounds",
        ),
        db.CheckConstraint(
            "consumed_at IS NULL OR (consumed_at >= created_at AND consumed_at < expires_at)",
            name="consumption_bounds",
        ),
        db.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at", name="revocation_bounds"
        ),
    )


class AdminAction(Identity, db.Model):
    """Immutable proposal: proof binds this ID; execution is an explicit POST."""

    __tablename__ = "admin_actions"
    actor_user_id = fk("users.id")
    actor_auth_version = db.Column(db.Integer, nullable=False)
    kind = db.Column(db.String(24), nullable=False)
    target_user_id = fk("users.id", nullable=True)
    expected_version = db.Column(db.Integer)
    payload = db.Column(JSONB, nullable=False)
    created_at = db.Column(UTCDateTime(), nullable=False)
    expires_at = db.Column(UTCDateTime(), nullable=False)
    executed_at = db.Column(UTCDateTime())
    __table_args__ = (
        choices("kind", ("create_user", "update_user", "reset_password")),
        db.CheckConstraint(
            "actor_auth_version > 0 AND jsonb_typeof(payload) = 'object'",
            name="proposal_shape",
        ),
        db.CheckConstraint(
            "(kind = 'create_user' AND target_user_id IS NULL AND expected_version IS NULL) OR (kind <> 'create_user' AND target_user_id IS NOT NULL AND expected_version IS NOT NULL AND expected_version > 0)",
            name="target_complete",
        ),
        db.CheckConstraint(
            "created_at < expires_at AND expires_at <= created_at + interval '10 minutes'",
            name="expiry_bounds",
        ),
        db.CheckConstraint(
            "executed_at IS NULL OR (executed_at >= created_at AND executed_at < expires_at)",
            name="execution_bounds",
        ),
    )
