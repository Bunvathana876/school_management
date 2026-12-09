"""Identity/security workspace. Academic policy is not a super-admin permission."""

from flask import Blueprint, redirect, render_template, request, session, url_for
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from app.forms.admin_super import (
    REASONS,
    AuditFilterForm,
    ConfirmActionForm,
    CreateUserForm,
    EditUserForm,
    ResetUserForm,
    UserFilterForm,
)
from app.security.decorators import object_required, role_required, step_up_required
from app.security.sessions import now_utc
from app.services import identity_service as identity
from app.services.audit_service import list_audit_logs

bp = Blueprint("admin_super", __name__, url_prefix="/admin/super")


@bp.get("/dashboard")
@role_required("super_admin")
def dashboard():
    return render_template("admin_super/dashboard.html")


@bp.get("/users")
@role_required("super_admin")
def users():
    form = UserFilterForm(request.args, meta={"csrf": False})
    if not form.validate():
        return render_template(
            "admin_super/users.html", form=form, rows=[], total=0, page=1, pages=0
        ), 422
    page = form.page.data
    rows, total = identity.list_accounts(
        q=(form.q.data or "").strip(),
        role=form.role.data or "",
        is_active=form.is_active.data or "",
        page=page,
    )
    return render_template(
        "admin_super/users.html",
        form=form,
        rows=rows,
        total=total,
        page=page,
        pages=(total + 24) // 25,
    )


def _prepare(kind, payload, form, template, **context):
    try:
        action_id = identity.prepare_admin_action(
            kind,
            payload,
            target_id=context.get("user", {}).get("id"),
            expected_version=form.expected_version.data
            if hasattr(form, "expected_version")
            else None,
        )
        return redirect(
            url_for("admin_super.confirm_action", action_id=action_id), code=303
        )
    except HTTPException as exc:
        if exc.code not in {400, 404, 409, 422, 429}:
            raise
        return render_template(
            template, form=form, error=exc.description, **context
        ), exc.code


@bp.route("/users/new", methods=["GET", "POST"])
@role_required("super_admin")
def create_user():
    form = CreateUserForm()
    if form.validate_on_submit():
        return _prepare(
            "create_user",
            {
                "role": form.role.data,
                "login_email": (form.login_email.data or "").strip(),
                "verified": form.verified.data,
            },
            form,
            "admin_super/create_user.html",
        )
    return render_template("admin_super/create_user.html", form=form), (
        422 if request.method == "POST" else 200
    )


@bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@role_required("super_admin")
@object_required(identity.account_exists)
def edit_user(user_id):
    user = identity.get_account(user_id)
    form = EditUserForm(
        data={
            "expected_version": user.version,
            "role": user.role,
            "is_active": "true" if user.is_active else "false",
        }
    )
    if form.validate_on_submit():
        return _prepare(
            "update_user",
            {
                "role": form.role.data,
                "is_active": form.is_active.data == "true",
                "reason": form.reason.data,
            },
            form,
            "admin_super/edit_user.html",
            user=user,
        )
    return render_template("admin_super/edit_user.html", form=form, user=user), (
        422 if request.method == "POST" else 200
    )


@bp.route("/users/<int:user_id>/reset-password", methods=["GET", "POST"])
@role_required("super_admin")
@object_required(identity.account_exists)
def reset_password(user_id):
    user = identity.get_account(user_id)
    form = ResetUserForm(data={"expected_version": user.version})
    if form.validate_on_submit():
        return _prepare(
            "reset_password",
            {"verified": form.verified.data},
            form,
            "admin_super/reset_password.html",
            user=user,
        )
    return render_template("admin_super/reset_password.html", form=form, user=user), (
        422 if request.method == "POST" else 200
    )


@bp.route("/actions/<int:action_id>/confirm", methods=["GET", "POST"])
@role_required("super_admin")
@object_required(identity.action_owned)
@step_up_required(action=identity.ADMIN_ACTION, confirmation_post=True)
def confirm_action(action_id):
    proposal, target = identity.get_admin_action(action_id)
    expired = not proposal.created_at <= now_utc() < proposal.expires_at
    if expired or proposal.executed_at is not None:
        return render_template(
            "admin_super/confirmation_closed.html",
            executed=proposal.executed_at is not None,
        ), 409
    form = ConfirmActionForm()
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            result = identity.execute_admin_action(action_id)
            if result["signed_out"]:
                session.clear()
                return redirect(url_for("auth.login"), code=303)
            return render_template("admin_super/result.html", result=result)
        except HTTPException as exc:
            if exc.code not in {400, 404, 409, 422}:
                raise
            error, status = exc.description, exc.code
        except IntegrityError:
            error, status = (
                "The account could not be changed. Review its latest details and start again.",
                409,
            )
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_super/confirm_action.html",
        proposal=proposal,
        target=target,
        form=form,
        reasons=REASONS,
        error=error,
    ), status


@bp.get("/audit-logs")
@role_required("super_admin")
def audit_logs():
    form = AuditFilterForm(request.args, meta={"csrf": False})
    if not form.validate():
        return render_template(
            "admin_super/audit_logs.html", form=form, rows=[], total=0, page=1, pages=0
        ), 422
    rows, total = list_audit_logs(
        actor_code=form.actor.data or "",
        action=form.action.data or "",
        target_table=form.target_table.data or "",
        date_from=form.date_from.data,
        date_to=form.date_to.data,
        page=form.page.data,
    )
    return render_template(
        "admin_super/audit_logs.html",
        form=form,
        rows=rows,
        total=total,
        page=form.page.data,
        pages=(total + 24) // 25,
    )


@bp.route("/settings", methods=["GET", "POST"])
@role_required("super_admin")
def settings():
    from app.security.decorators import deny_access

    deny_access("role")
