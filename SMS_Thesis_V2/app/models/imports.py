"""Creator-bound, expiring CSV previews; never credentials or login accounts."""

from sqlalchemy.dialects.postgresql import JSONB

from app.extensions import db
from app.models.base import Identity, UTCDateTime, choices, fk


class ImportJob(Identity, db.Model):
    __tablename__ = "import_jobs"
    actor_user_id = fk("users.id")
    actor_auth_version = db.Column(db.Integer, nullable=False)
    kind = db.Column(db.String(16), nullable=False)
    input_digest = db.Column(db.String(64), nullable=False)
    payload_digest = db.Column(db.String(64), nullable=False)
    payload = db.Column(JSONB, nullable=False)
    row_count = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(16), nullable=False, default="preview")
    result = db.Column(JSONB, nullable=False, default=list)
    created_at = db.Column(UTCDateTime(), nullable=False)
    expires_at = db.Column(UTCDateTime(), nullable=False)
    committed_at = db.Column(UTCDateTime())
    __table_args__ = (
        choices("kind", ("students", "teachers", "parent_links")),
        choices("status", ("preview", "committed", "expired")),
        db.CheckConstraint(
            "actor_auth_version > 0 AND row_count BETWEEN 1 AND 200 "
            "AND input_digest ~ '^[0-9a-f]{64}$' AND payload_digest ~ '^[0-9a-f]{64}$'",
            name="import_shape",
        ),
        db.CheckConstraint(
            "created_at < expires_at AND expires_at <= created_at + interval '15 minutes'",
            name="expiry_bounds",
        ),
        db.CheckConstraint(
            "jsonb_typeof(payload) = 'object' AND octet_length(payload::text) <= 524288 "
            "AND jsonb_typeof(result) = 'array' AND octet_length(result::text) <= 65536",
            name="payload_bounds",
        ),
        db.CheckConstraint(
            "(status = 'preview' AND payload <> '{}'::jsonb AND result = '[]'::jsonb AND committed_at IS NULL) OR "
            "(status = 'committed' AND payload = '{}'::jsonb AND jsonb_array_length(result) = row_count "
            "AND committed_at IS NOT NULL AND committed_at >= created_at AND committed_at < expires_at) OR "
            "(status = 'expired' AND payload = '{}'::jsonb AND result = '[]'::jsonb AND committed_at IS NULL)",
            name="lifecycle",
        ),
    )
