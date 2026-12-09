"""Five-gate request entry: explicit classification, live session, role and scope."""

from flask import abort, current_app, g, redirect, request, session, url_for
from sqlalchemy.exc import SQLAlchemyError
from uuid import uuid4

from app.security.decorators import PHASE_ENDPOINTS, PUBLIC_ENDPOINTS
from app.security.sessions import (
    SessionRejected,
    touch_activity,
    verify_browser_session,
)
from app.services.audit_service import record_security_event


def audit_denial(action, reason, *, actor_id=None, session_id=None):
    identity = getattr(g, "sms_identity", None)
    if identity:
        actor_id, session_id = identity.user.id, identity.record.id
    try:
        record_security_event(
            action, actor_id=actor_id, session_id=session_id, reason_code=reason
        )
    except SQLAlchemyError:
        # Required logging failure never grants access; no SQL/credential details.
        abort(503)


def auth_destination(endpoint, *, status=403):
    """Safe HTML navigation only, and only to a correctly classified handler."""
    view = current_app.view_functions.get(endpoint)
    access = getattr(view, "_sms_access", None)
    valid = (endpoint in PUBLIC_ENDPOINTS and access == "public") or (
        endpoint in PHASE_ENDPOINTS
        and access == "phase"
        and bool(getattr(view, "_sms_phases", frozenset()))
        and view._sms_phases <= PHASE_ENDPOINTS[endpoint]
    )
    html = (
        request.accept_mimetypes.best_match(["text/html", "application/json"])
        == "text/html"
    )
    if (
        request.method in {"GET", "HEAD"}
        and html
        and valid
        and endpoint != request.endpoint
    ):
        return redirect(url_for(endpoint))
    abort(status)


def register_transport_guard(app):
    @app.before_request
    def transport():
        g.pop("sms_identity", None)
        g.pop("_login_user", None)  # Flask-Login caches this within the app context.
        g.sms_request_id = uuid4()
        if app.config["REQUIRE_HTTPS"] and not request.is_secure:
            abort(400)
        if len(request.headers.get("User-Agent", "")) > 1024:
            abort(400)


def register_session_guard(app):
    @app.before_request
    def enforce_session():
        if request.endpoint is None:
            return None  # Preserve generic 404/405 without leaking object existence.
        if request.endpoint == "static":
            filename = (request.view_args or {}).get("filename", "")
            if filename.split("/", 1)[0] in {"css", "js", "fonts"}:
                return None
            abort(404)
        view = app.view_functions.get(request.endpoint)
        access = getattr(view, "_sms_access", None)
        if (
            access == "public"
            and request.endpoint in PUBLIC_ENDPOINTS
            and getattr(view, "_sms_public", False) is True
        ):
            return None
        if access not in {"phase", "full"}:
            # No identity is loaded for undeclared endpoints. Logging must not make
            # basic health/404 checks depend on a database connection.
            abort(403)
        if access == "phase" and (
            request.endpoint not in PHASE_ENDPOINTS
            or not getattr(view, "_sms_phases", frozenset())
            or not view._sms_phases <= PHASE_ENDPOINTS[request.endpoint]
        ):
            abort(403)
        if access == "full" and not getattr(view, "_sms_roles", frozenset()):
            abort(403)
        try:
            identity = verify_browser_session()
        except SessionRejected as exc:
            session.clear()
            event = (
                "SESSION_HIJACK_DETECTED"
                if exc.reason == "ua"
                else (
                    "SESSION_EXPIRED"
                    if exc.reason in {"idle", "absolute"}
                    else "AUTHORIZATION_DENIED"
                    if exc.reason in {"missing", "invalid"}
                    else "SESSION_REVOKED"
                )
            )
            if not exc.audited:
                audit_denial(
                    event, exc.reason, actor_id=exc.actor_id, session_id=exc.session_id
                )
            return auth_destination("auth.login")
        except SQLAlchemyError:
            session.clear()
            abort(503)
        g.sms_identity = identity
        # Ignore legacy Flask-Login/role/proof cookie fields. A malformed remember
        # cookie must neither authenticate nor block a valid server token.
        for key in (
            "_user_id",
            "_fresh",
            "_id",
            "_remember_seconds",
            "role",
            "phase",
            "mfa_verified",
            "bound_ua",
            "last_seen",
            "step_up_verified_at",
        ):
            session.pop(key, None)
        session["_remember"] = "clear"
        required = identity.phase
        if access == "phase" and required in view._sms_phases:
            return None
        if required != "full":
            endpoint = (
                "auth.change_password"
                if required == "pending_password"
                else (
                    "auth.mfa_verify" if identity.user.mfa_enabled else "auth.mfa_setup"
                )
            )
            return auth_destination(endpoint)
        if access != "full":
            abort(403)
        if identity.user.role not in view._sms_roles:
            audit_denial("AUTHORIZATION_DENIED", "role")
            abort(403)
        policy = getattr(view, "_sms_object_policy", None)
        if request.view_args and policy is None:
            audit_denial("AUTHORIZATION_DENIED", "object")
            abort(403)
        if (
            policy is not None
            and policy(identity.user, **(request.view_args or {})) is not True
        ):
            audit_denial("AUTHORIZATION_DENIED", "object")
            abort(403)
        if getattr(view, "_sms_touch_activity", False):
            try:
                touch_activity(identity)
            except SessionRejected:
                session.clear()
                return auth_destination("auth.login")
            except SQLAlchemyError:
                abort(503)
        return None
