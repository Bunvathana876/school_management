"""Thin authentication routes; credentials and mutations belong to the service."""

import base64
from io import BytesIO

import pyotp
import qrcode
from flask import (
    Blueprint,
    abort,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app.forms.auth import (
    ActionForm,
    ChangePasswordForm,
    CodeForm,
    LoginForm,
    StepUpForm,
)
from app.security.decorators import ROLES, auth_phase_required, public, role_required
from app.security.sessions import TOKEN_KEY, SessionRejected, now_utc
from app.services import identity_service as identity

bp = Blueprint("auth", __name__)
ROLE_HOMES = {
    "super_admin": "admin_super.dashboard",
    "academic_admin": "admin_academic.dashboard",
    "teacher": "teacher.dashboard",
    "student": "portal.student_dashboard",
    "parent": "portal.parent_dashboard",
}


@bp.app_errorhandler(SessionRejected)
def stale_authentication(_error):
    session.clear()
    return render_template("errors/403.html"), 403


def complete(result):
    session.clear()
    session[TOKEN_KEY] = result.token
    session["_remember"] = "clear"
    return redirect(result.destination, code=303)


@bp.route("/login", methods=["GET", "POST"])
@public
def login():
    form, error = LoginForm(), None
    if form.validate_on_submit():
        result = identity.login(form.identifier.data, form.password.data)
        if result:
            return complete(result)
        error = identity.GENERIC_FAILURE
    return render_template("auth/login.html", form=form, error=error), (
        401 if error else 422 if request.method == "POST" else 200
    )


@bp.route("/change-password", methods=["GET", "POST"])
@auth_phase_required("pending_password", "full")
def change_password():
    form, error = ChangePasswordForm(), None
    if form.validate_on_submit():
        result, error = identity.change_password(
            form.current_password.data, form.new_password.data
        )
        if result:
            return complete(result)
    return render_template("auth/change_password.html", form=form, error=error), (
        422 if request.method == "POST" else 200
    )


@bp.route("/mfa/setup", methods=["GET", "POST"])
@auth_phase_required("pending_mfa")
def mfa_setup():
    if g.sms_identity.user.mfa_enabled:
        return redirect(url_for("auth.mfa_verify"), code=303)
    form, start_form, error = CodeForm(), ActionForm(), None
    if request.method == "POST" and request.form.get("intent") == "begin":
        if not start_form.validate_on_submit():
            abort(400)
        secret = identity.enrollment_secret(begin=True)
        if secret is None:
            error = identity.PROOF_FAILURE
    else:
        if form.validate_on_submit():
            result = identity.verify_mfa(form.code.data, enroll=True)
            if result:
                return complete(result)
            error = identity.PROOF_FAILURE
        secret = identity.enrollment_secret()
    qr = None
    if secret:
        uri = pyotp.TOTP(secret).provisioning_uri(
            name=g.sms_identity.user.user_code, issuer_name="SMS"
        )
        buffer = BytesIO()
        qrcode.make(uri, box_size=6, border=4).save(buffer, format="PNG")
        qr = base64.b64encode(buffer.getvalue()).decode("ascii")
    return render_template(
        "auth/mfa_setup.html", form=form, start_form=start_form, error=error, qr=qr
    ), (422 if error else 200)


@bp.route("/mfa/verify", methods=["GET", "POST"])
@auth_phase_required("pending_mfa")
def mfa_verify():
    if not g.sms_identity.user.mfa_enabled:
        return redirect(url_for("auth.mfa_setup"), code=303)
    form, error = CodeForm(), None
    if form.validate_on_submit():
        result = identity.verify_mfa(form.code.data)
        if result:
            return complete(result)
        error = identity.PROOF_FAILURE
    return render_template("auth/mfa_verify.html", form=form, error=error), (
        422 if request.method == "POST" else 200
    )


@bp.route("/step-up", methods=["GET", "POST"])
@auth_phase_required("full")
def step_up_verify():
    record = g.sms_identity.record
    if (
        not record.challenge_expires_at
        or now_utc() >= record.challenge_expires_at
        or not identity.confirmation_url(record)
    ):
        return render_template("auth/step_up.html", expired=True), 409
    form, error = StepUpForm(), None
    if form.validate_on_submit():
        result = identity.step_up(form.password.data, form.code.data)
        if result:
            return complete(result)
        error = identity.PROOF_FAILURE
    return render_template(
        "auth/step_up.html", form=form, error=error, expired=False
    ), (422 if request.method == "POST" else 200)


@bp.post("/logout")
@auth_phase_required("pending_password", "pending_mfa", "full")
def logout():
    identity.logout()
    session.clear()
    session["_remember"] = "clear"
    return redirect(url_for("auth.login"), code=303)


@bp.get("/dashboard")
@role_required(*ROLES)
def dashboard():
    return redirect(url_for(ROLE_HOMES[g.sms_identity.user.role]))
