"""Server-authoritative session validation. Issuance uses identity_service."""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re

from flask import (
    g,
    has_request_context,
    request,
    session as browser_session,
)
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import AuthSession, User
from app.services.audit_service import fingerprint, append_security_event

TOKEN_KEY = "sms_session_token"
IDLE_LIMIT = timedelta(minutes=20)
ABSOLUTE_LIMIT = timedelta(hours=8)
ADMIN_ROLES = frozenset({"super_admin", "academic_admin"})


def now_utc():
    return datetime.now(timezone.utc)


def token_digest(token):
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", token):
        return None
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def lock_security_writes(session):
    # Same order as the Stage 2 write protocol, before row locks.
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended('sms:domain-write', 0))")
    )


@dataclass(frozen=True)
class VerifiedSession:
    user: User
    record: AuthSession
    phase: str


class SessionRejected(Exception):
    def __init__(self, reason, actor_id=None, session_id=None, *, audited=False):
        self.reason, self.actor_id, self.session_id = reason, actor_id, session_id
        self.audited = audited
        super().__init__(reason)


def validate_record(record, user, now, ua):
    if record.revoked_at is not None:
        return "revoked"
    if not user.is_active or user.deleted_at is not None:
        return "inactive"
    if record.auth_version != user.auth_version:
        return "auth_version"
    if (
        now < record.issued_at
        or now < record.last_seen_at
        or now < record.password_verified_at
    ):
        return "clock"
    if now >= min(
        record.absolute_expires_at, record.password_verified_at + ABSOLUTE_LIMIT
    ):
        return "absolute"
    if now - record.last_seen_at >= IDLE_LIMIT:
        return "idle"
    if not hmac.compare_digest(record.ua_fingerprint, fingerprint(ua, "ua")):
        return "ua"
    if record.mfa_verified_at is not None and record.mfa_verified_at > now:
        return "clock"
    return None


def required_phase(record, user):
    if user.must_change_password:
        return "pending_password"
    if (user.role in ADMIN_ROLES or user.mfa_enabled) and (
        not user.mfa_enabled or record.mfa_verified_at is None
    ):
        return "pending_mfa"
    # A pending server record cannot be promoted with cookie flags or a changed
    # account flag. Identity transitions must revoke and issue a rotated token.
    return record.phase


def verify_browser_session():
    digest = token_digest(browser_session.get(TOKEN_KEY))
    if digest is None:
        raise SessionRejected("missing")
    rejected = None
    with Session(db.engine, expire_on_commit=False) as store, store.begin():
        lock_security_writes(store)
        record = store.scalar(
            select(AuthSession)
            .where(AuthSession.token_digest == digest)
            .with_for_update()
        )
        if record is None:
            raise SessionRejected("invalid")
        user = store.get(User, record.user_id)
        now = now_utc()
        reason = validate_record(
            record, user, now, request.headers.get("User-Agent", "")
        )
        if reason:
            if record.revoked_at is None:
                record.revoked_at = now
            action = (
                "SESSION_HIJACK_DETECTED"
                if reason == "ua"
                else "SESSION_EXPIRED"
                if reason in {"idle", "absolute"}
                else "SESSION_REVOKED"
            )
            append_security_event(
                store,
                action,
                actor_id=user.id,
                session_id=record.id,
                reason_code=reason,
            )
            rejected = SessionRejected(reason, user.id, record.id, audited=True)
        else:
            result = VerifiedSession(user, record, required_phase(record, user))
    if rejected:
        raise rejected
    return result


def touch_activity(context):
    """Explicit foreground endpoints only. Never revive an expired session."""
    with Session(db.engine) as store, store.begin():
        lock_security_writes(store)
        record = store.get(AuthSession, context.record.id, with_for_update=True)
        user = store.get(User, context.user.id)
        now = now_utc()
        if not record or validate_record(
            record, user, now, request.headers.get("User-Agent", "")
        ):
            raise SessionRejected("revoked", context.user.id, context.record.id)
        record.last_seen_at = now


def verified_current_user():
    """Flask-Login adapter. Cookie IDs/remember cookies never restore identity."""
    if not has_request_context():
        return None
    context = getattr(g, "sms_identity", None)
    return context.user if context is not None and context.phase == "full" else None


@contextmanager
def authorized_transaction(*allowed_roles, object_check=None, step_up_action=None):
    """Service boundary: reauthorize under the shared write lock, then commit once.

    object_check(actor, store) must return True for the exact objects/fields/state.
    The caller writes domain data and calls log_audit(session=store) before exit.
    Exceptions roll back both; a denied event is recorded only after releasing locks.
    """
    from app.security.decorators import ROLES
    from app.security.session_guard import audit_denial
    from flask import abort

    if not allowed_roles or set(allowed_roles) - ROLES or not callable(object_check):
        raise ValueError("A service requires explicit roles and an object policy")
    digest = token_digest(browser_session.get(TOKEN_KEY))
    denied = None
    try:
        with Session(db.engine, expire_on_commit=False) as store, store.begin():
            lock_security_writes(store)
            record = (
                store.scalar(
                    select(AuthSession)
                    .where(AuthSession.token_digest == digest)
                    .with_for_update()
                )
                if digest
                else None
            )
            user = store.get(User, record.user_id) if record else None
            now = now_utc()
            if (
                not record
                or validate_record(
                    record, user, now, request.headers.get("User-Agent", "")
                )
                or required_phase(record, user) != "full"
            ):
                raise SessionRejected("phase")
            if user.role not in allowed_roles:
                raise SessionRejected("role", user.id, record.id)
            if object_check(user, store) is not True:
                raise SessionRejected("object", user.id, record.id)
            if step_up_action is not None:
                from app.security.step_up import action_digest

                proof = record.step_up_verified_at
                if (
                    proof is None
                    or record.step_up_action_digest != action_digest(step_up_action)
                    or not timedelta(0) <= now - proof < timedelta(seconds=300)
                ):
                    raise SessionRejected("step_up", user.id, record.id)
                if (user.role in ADMIN_ROLES or user.mfa_enabled) and (
                    record.mfa_verified_at is None or record.mfa_verified_at < proof
                ):
                    raise SessionRejected("step_up", user.id, record.id)
            yield store, user
    except SessionRejected as exc:
        denied = exc
    if denied is not None:
        audit_denial(
            "AUTHORIZATION_DENIED",
            denied.reason,
            actor_id=denied.actor_id,
            session_id=denied.session_id,
        )
        abort(403)
