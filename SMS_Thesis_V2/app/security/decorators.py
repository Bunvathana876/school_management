"""Explicit access declarations; authorization remains server-side and fail closed."""

from functools import wraps

from flask import abort, g
from flask_login import current_user

ROLES = frozenset({"super_admin", "academic_admin", "teacher", "student", "parent"})
PUBLIC_ENDPOINTS = frozenset({"health", "auth.login", "auth.reset_password"})
PHASE_ENDPOINTS = {
    "auth.change_password": frozenset({"pending_password", "full"}),
    "auth.mfa_setup": frozenset({"pending_mfa"}),
    "auth.mfa_verify": frozenset({"pending_mfa"}),
    "auth.logout": frozenset({"pending_password", "pending_mfa", "full"}),
    "auth.step_up_verify": frozenset({"full"}),
}


def _declare(view, access):
    if getattr(view, "_sms_access", access) != access:
        raise ValueError("Conflicting route access declarations")
    view._sms_access = access
    return view


def public(view):
    """Only the reviewed endpoint allowlist can use this declaration; never MFA."""
    _declare(view, "public")
    view._sms_public = True
    return view


def auth_phase_required(*phases):
    """Declare auth transition endpoints without granting a full identity."""
    if not phases or set(phases) - {"pending_password", "pending_mfa", "full"}:
        raise ValueError("Invalid authentication phases")

    def decorate(view):
        _declare(view, "phase")
        view._sms_phases = frozenset(phases)
        return view

    return decorate


def deny_access(reason, *, status=403):
    from app.security.session_guard import audit_denial

    audit_denial("AUTHORIZATION_DENIED", reason)
    abort(status)


def role_required(*allowed_roles, touch_activity=True):
    if not allowed_roles or set(allowed_roles) - ROLES:
        raise ValueError("Declare at least one known role")

    def decorate(view):
        _declare(view, "full")

        @wraps(view)
        def wrapped(*args, **kwargs):
            identity = getattr(g, "sms_identity", None)
            if (
                identity is None
                or identity.phase != "full"
                or not current_user.is_authenticated
            ):
                deny_access("phase")
            if not current_user.is_active or current_user.role not in allowed_roles:
                deny_access("role")
            return view(*args, **kwargs)

        wrapped._sms_roles = frozenset(allowed_roles)
        wrapped._sms_touch_activity = bool(touch_activity)
        return wrapped

    return decorate


def object_required(check):
    """Preflight before step-up regardless of decorator order; recheck in service.

    check receives the trusted user and route kwargs, and must return literal True.
    It must only read scoped data. Mutations must reauthorize under write locks.
    """
    if not callable(check):
        raise TypeError("Object policy must be callable")

    def decorate(view):
        view._sms_object_policy = check
        return view

    return decorate


def step_up_required(
    max_age_seconds=300,
    *,
    action=None,
    confirmation_endpoint=None,
    confirmation_post=False,
):
    if type(max_age_seconds) is not int or not 0 < max_age_seconds <= 300:
        raise ValueError("Step-up maximum age must be 1–300 seconds")

    def decorate(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            from app.security.step_up import enforce_step_up

            response = enforce_step_up(
                max_age_seconds,
                action,
                confirmation_endpoint,
                confirmation_post=confirmation_post,
            )
            return response if response is not None else view(*args, **kwargs)

        wrapped._sms_step_up = True
        return wrapped

    return decorate
