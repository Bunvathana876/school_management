"""Academic setup, class rosters, dated enrollments, and guardian links."""

from datetime import timedelta

from flask import redirect, render_template, request, url_for
from wtforms.fields.choices import SelectChoice

from app.blueprints.admin_academic.common import ERRORS, bp, failure, fill_choices, page_number
from app.forms.academic import (
    FORMS,
    ConfirmationForm,
    EnrollmentForm,
    LinkForm,
    OfferingForm,
    ProfileForm,
    TransferForm,
)
from app.security.decorators import object_required, role_required, step_up_required
from app.services import academic_service as service
from app.services import enrollment_service as enrollment


@bp.get("/dashboard")
@role_required("academic_admin")
def dashboard():
    return render_template("admin_academic/dashboard.html", resources=service.RESOURCES)


@bp.get("/<resource>")
@role_required("academic_admin")
@object_required(service.resource_scope)
def directory(resource):
    spec = service.resource(resource)
    page = page_number()
    q = request.args.get("q", "").strip()
    rows, total = service.list_resource(resource, page=page, q=q)
    return render_template(
        "admin_academic/directory.html",
        resource=resource,
        title=spec[1],
        rows=rows,
        total=total,
        page=page,
        pages=(total + 24) // 25,
        q=q,
    )


@bp.route("/<resource>/new", methods=["GET", "POST"])
@bp.route("/<resource>/<int:row_id>/edit", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.resource_scope)
def editor(resource, row_id=None):
    _model, title, fields, _ = service.resource(resource)
    row = service.read_resource(resource, row_id) if row_id else None
    values = {key: getattr(row, key) for key in fields} if row else {}
    if row:
        values["expected_version"] = row.version
        if "end_exclusive" in values:
            values["last_date"] = values.pop("end_exclusive") - timedelta(days=1)
        if "is_active" in values:
            values["is_active"] = "true" if values["is_active"] else "false"
        if "homeroom_teacher_id" in values:
            values["homeroom_teacher_id"] = values["homeroom_teacher_id"] or 0
    form = FORMS[resource](data=values)
    fill_choices(form)
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            data = {key: form[key].data for key in fields if key != "end_exclusive"}
            for key, value in data.items():
                if isinstance(value, str):
                    data[key] = value.strip()
            if "end_exclusive" in fields:
                data["start_date"], data["end_exclusive"] = service.interval(
                    form.start_date.data, form.last_date.data
                )
            if "is_active" in data:
                data["is_active"] = data["is_active"] == "true"
            if "homeroom_teacher_id" in data:
                data["homeroom_teacher_id"] = data["homeroom_teacher_id"] or None
            service.save_resource(
                resource,
                data,
                row_id=row_id,
                expected_version=form.expected_version.data,
                reason=form.reason.data,
            )
            return redirect(
                url_for("admin_academic.directory", resource=resource), code=303
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title=("Edit " if row else "Create ") + title,
        resource=resource,
        row=row,
        error=error,
    ), status


@bp.route("/profiles/<kind>/new", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.profile_scope)
def register_profile(kind):
    accounts = service.profile_accounts(kind)
    form = ProfileForm()
    form.user_id.choices = [SelectChoice(v, label) for v, label in accounts]
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            service.register_profile(
                kind,
                {
                    k: (
                        form[k].data.strip()
                        if isinstance(form[k].data, str)
                        else form[k].data
                    )
                    for k in ("profile_code", "full_name_kh", "full_name_en", "user_id")
                },
            )
            return redirect(url_for("admin_academic.dashboard"), code=303)
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title="Register " + kind[:-1] + " profile",
        resource=None,
        row=None,
        error=error,
    ), status


@bp.route("/curricula/<int:row_id>/subjects/new", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.curriculum_scope)
def add_offering(row_id):
    row = service.read_resource("curricula", row_id)
    form = OfferingForm(data={"expected_version": row.version})
    fill_choices(form)
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            service.add_offering(
                row_id,
                form.subject_id.data,
                form.is_required.data,
                form.expected_version.data,
            )
            return redirect(
                url_for("admin_academic.directory", resource="curricula"), code=303
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title=f"Add subject to curriculum #{row.id}",
        resource="curricula",
        row=row,
        error=error,
    ), status


@bp.get("/classes/<int:section_id>")
@role_required("academic_admin")
@object_required(service.class_scope)
def class_detail(section_id):
    page = page_number()
    section, term, rows, total = enrollment.roster(section_id, page)
    return render_template(
        "admin_academic/roster.html",
        section=section,
        term=term,
        rows=rows,
        total=total,
        page=page,
        pages=(total + 24) // 25,
        today=service.today(),
    )


@bp.route("/classes/<int:section_id>/enroll", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.class_scope)
def enroll(section_id):
    section = service.read_resource("classes", section_id)
    term = service.read_resource("terms", section.term_id)
    form = EnrollmentForm(
        data={
            "start_date": max(term.start_date, service.today()),
            "last_date": term.end_exclusive - timedelta(days=1),
        }
    )
    fill_choices(form)
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            first, end = service.interval(form.start_date.data, form.last_date.data)
            enrollment.enroll(form.student_id.data, section_id, first, end)
            return redirect(
                url_for("admin_academic.class_detail", section_id=section_id), code=303
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title="Enroll in " + section.code,
        resource="classes",
        row=None,
        error=error,
    ), status


@bp.route("/enrollments/<int:enrollment_id>/transfer", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.enrollment_scope)
def transfer(enrollment_id):
    old, source, student, options = enrollment.transfer_context(enrollment_id)
    form = TransferForm(
        data={"expected_version": old.version, "effective_date": service.today()}
    )
    form.destination_id.choices = [SelectChoice(v, label) for v, label in options]
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            enrollment.transfer(
                enrollment_id,
                form.destination_id.data,
                form.effective_date.data,
                form.expected_version.data,
            )
            return redirect(
                url_for(
                    "admin_academic.class_detail", section_id=form.destination_id.data
                ),
                code=303,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title=f"Transfer {student.student_code} from {source.code}",
        resource="classes",
        row=None,
        error=error,
    ), status


@bp.get("/parent-links")
@role_required("academic_admin")
def parent_links():
    page = page_number()
    rows, total = service.list_links(page)
    return render_template(
        "admin_academic/parent_links.html",
        rows=rows,
        total=total,
        page=page,
        pages=(total + 24) // 25,
    )


@bp.route("/parent-links/new", methods=["GET", "POST"])
@role_required("academic_admin")
def create_link():
    form = LinkForm()
    fill_choices(form)
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            link_id, version = service.prepare_link(
                {
                    k: form[k].data
                    for k in (
                        "guardian_id",
                        "student_id",
                        "relationship_kh",
                        "relationship_en",
                        "verification_reference",
                        "verified",
                    )
                }
            )
            return redirect(
                url_for(
                    "admin_academic.confirm_link",
                    link_id=link_id,
                    expected_version=version,
                    operation="verify",
                ),
                code=303,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/editor.html",
        form=form,
        title="Prepare guardian authority",
        resource=None,
        row=None,
        error=error,
    ), status


@bp.route(
    "/parent-links/<int:link_id>/<int:expected_version>/<operation>",
    methods=["GET", "POST"],
)
@role_required("academic_admin")
@object_required(service.link_scope)
@step_up_required(action=service.LINK_ACTION, confirmation_post=True)
def confirm_link(link_id, expected_version, operation):
    link, guardian, student = service.read_link(link_id)
    form = ConfirmationForm()
    error = None
    status = 200
    if form.validate_on_submit():
        try:
            service.confirm_link(link_id, expected_version, operation)
            return redirect(url_for("admin_academic.parent_links"), code=303)
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/confirm_link.html",
        form=form,
        link=link,
        guardian=guardian,
        student=student,
        operation=operation,
        error=error,
    ), status
