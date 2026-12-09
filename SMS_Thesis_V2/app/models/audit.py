"""Append-only, minimized audit records. Use audit_service to construct payloads."""

from sqlalchemy.dialects.postgresql import JSONB

from app.extensions import db
from app.models.base import Identity, UTCDateTime, fk, utc_now


class AuditLog(Identity, db.Model):
    __tablename__ = "audit_logs"
    actor_user_id = fk("users.id", nullable=True)
    action = db.Column(db.String(64), nullable=False)
    target_type = db.Column(db.String(64), nullable=False)
    target_id = db.Column(db.String(128))
    before_data = db.Column(JSONB(none_as_null=True))
    after_data = db.Column(JSONB(none_as_null=True))
    reason = db.Column(db.String(500), nullable=False)
    request_id = db.Column(db.Uuid, nullable=False, index=True)
    source_context = db.Column(JSONB, nullable=False)
    created_at = db.Column(
        UTCDateTime(), nullable=False, default=utc_now, server_default=db.func.now()
    )
    __table_args__ = (
        db.Index("ix_audit_logs_security_window", "action", "created_at"),
        db.CheckConstraint(
            "before_data IS NULL OR jsonb_typeof(before_data) = 'object'",
            name="before_object",
        ),
        db.CheckConstraint(
            "after_data IS NULL OR jsonb_typeof(after_data) = 'object'",
            name="after_object",
        ),
        db.CheckConstraint(
            "jsonb_typeof(source_context) = 'object'", name="source_object"
        ),
    )
