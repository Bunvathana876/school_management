"""Action-bound proof checks and explicit confirmation, without mutation replay."""

import hashlib
import json
import re
from datetime import timedelta

from flask import abort, current_app, g, request, url_for
from flask import session as browser_session
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import AuthSession, User
from app.security.sessions import (
    lock_security_writes,
    now_utc,
    required_phase,
    validate_record,
)
from app.services.audit_service import append_security_event


def action_digest(action=None, *, method=None):
    label = action or request.endpoint
    if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", label):
        raise ValueError("Invalid server action identifier")
    args = request.view_args or {}
    if any(
        not isinstance(k, str)
        or not isinstance(v, (int, str))
        or isinstance(v, bool)
        or len(str(v)) > 128
        for k, v in args.items()
    ):
        raise ValueError("Action requires bounded route identifiers")
    # Route/object/method binding, never query parameters, request bodies or tokens.
    value = json.dumps(
        [label, request.endpoint, method or request.method, args],
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(value.encode()).hexdigest()


def enforce_step_up(
    max_age_seconds, action, confirmation_endpoint, *, confirmation_post=False
):
    from app.security.session_guard import auth_destination

    identity = getattr(g, "sms_identity", None)
    if identity is None or identity.phase != "full":
        abort(403)
    # Explicit confirmation GET may prepare proof for its own POST, only for
    # reviewed confirmations: immutable actor-owned AdminAction or a guardian
    # link bound to its exact version/operation. Other routes keep method binding.
    confirmation_routes = {
        "admin_super.confirm_action": {"action_id"},
        "admin_academic.confirm_link": {"link_id", "expected_version", "operation"},
        "admin_academic.confirm_attendance_correction": {"correction_id"},
        "admin_academic.confirm_grade_correction": {"correction_id"},
        "admin_academic.freeze_policy": {"policy_id", "expected_version"},
        "admin_academic.confirm_publication": {"publication_id"},
    }
    if confirmation_post and (
        request.endpoint not in confirmation_routes
        or set(request.view_args or {}) != confirmation_routes[request.endpoint]
        or request.method not in {"GET", "HEAD", "POST"}
    ):
        abort(403)
    digest = action_digest(action, method="POST" if confirmation_post else None)
    destination = confirmation_endpoint or request.endpoint
    view = current_app.view_functions.get(destination)
    # The future proof route may redirect only to a declared GET confirmation;
    # it must re-render and require a new explicit CSRF-protected submit.
    if getattr(view, "_sms_access", None) != "full" or not getattr(
        view, "_sms_roles", None
    ):
        abort(403)
    args = dict(request.view_args or {})
    rules = [
        r for r in current_app.url_map.iter_rules(destination) if "GET" in r.methods
    ]
    if not any(set(r.arguments) == set(args) for r in rules):
        abort(403)
    confirmation = url_for(destination, **args)
    if (
        not confirmation.startswith("/")
        or confirmation.startswith("//")
        or "\\" in confirmation
    ):
        abort(403)
    with Session(db.engine) as store, store.begin():
        lock_security_writes(store)
        record = store.get(AuthSession, identity.record.id, with_for_update=True)
        user = store.get(User, identity.user.id)
        now = now_utc()
        if (
            not record
            or validate_record(record, user, now, request.headers.get("User-Agent", ""))
            or required_phase(record, user) != "full"
        ):
            abort(403)
        proof = record.step_up_verified_at
        if (
            proof is not None
            and record.step_up_action_digest == digest
            and timedelta(0) <= now - proof < timedelta(seconds=max_age_seconds)
            and (
                user.role not in {"super_admin", "academic_admin"}
                or (
                    record.mfa_verified_at is not None
                    and record.mfa_verified_at >= proof
                )
            )
        ):
            return None
        record.pending_action_digest = digest
        record.confirmation_endpoint = destination
        record.confirmation_view_args = args
        record.challenge_expires_at = min(
            record.absolute_expires_at, now + timedelta(minutes=5)
        )
        record.step_up_verified_at = None
        record.step_up_action_digest = None
        append_security_event(
            store,
            "STEP_UP_REQUIRED",
            actor_id=user.id,
            session_id=record.id,
            reason_code="step_up",
        )
    # Compatibility display hint only; never trusted as a destination or proof.
    browser_session.pop("step_up_verified_at", None)
    browser_session["step_up_next"] = confirmation
    return auth_destination("auth.step_up_verify")
