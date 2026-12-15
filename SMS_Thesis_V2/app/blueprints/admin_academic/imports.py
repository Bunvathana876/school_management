"""CSV import upload, preview, commit, summary, and imported link review."""

from flask import Response, redirect, render_template, request, url_for
from werkzeug.exceptions import BadRequest
from wtforms.fields.choices import SelectChoice

from app.blueprints.admin_academic.common import ERRORS, bp, failure
from app.forms.imports import ImportCommitForm, ImportedLinkReviewForm, ImportForm
from app.security.decorators import object_required, role_required
from app.services import academic_service as service
from app.services import import_service as imports


@bp.route("/import", methods=["GET", "POST"])
@role_required("academic_admin")
def import_upload():
    form = ImportForm()
    form.term_id.choices = [SelectChoice(0, "Select a term for student enrollment")] + [
        SelectChoice(v, label) for v, label in service.choice_data()["term_id"]
    ]
    error, rows, status = None, None, 200
    if form.validate_on_submit():
        try:
            context = {}
            if form.kind.data == "students":
                first, end = service.interval(form.first.data, form.last.data)
                context = {
                    "term_id": form.term_id.data,
                    "first": first.isoformat(),
                    "end": end.isoformat(),
                }
            job_id, rows = imports.create_preview(
                form.upload.data.stream, form.kind.data, context
            )
            if job_id:
                return redirect(
                    url_for("admin_academic.import_preview", job_id=job_id), code=303
                )
            error, status = (
                "Nothing imported. Correct every row error and upload the file again.",
                422,
            )
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/import_upload.html",
        form=form,
        error=error,
        rows=rows,
        headers=imports.HEADERS.get(form.kind.data, ()),
        templates=imports.HEADERS,
    ), status


@bp.get("/import/template")
@role_required("academic_admin")
def import_template():
    kind = request.args.get("kind", "")
    if kind not in imports.HEADERS:
        raise BadRequest("Select a supported template.")
    return Response(
        (",".join(imports.HEADERS[kind]) + "\r\n").encode("utf-8-sig"),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="sms-{kind}-template.csv"'
        },
    )


@bp.route("/import/<int:job_id>", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(imports.job_scope)
def import_preview(job_id):
    job = imports.read_job(job_id)
    form = ImportCommitForm()
    rows = job.payload.get("rows", [])
    error, status = None, 200
    if form.validate_on_submit():
        try:
            imports.commit_import(job_id)
            return redirect(
                url_for("admin_academic.import_preview", job_id=job_id), code=303
            )
        except imports.StaleImport as exc:
            error, status, rows = exc.description, 409, exc.rows or rows
        except ERRORS as exc:
            error, status = failure(exc)
    elif request.method == "POST":
        status = 422
    return render_template(
        "admin_academic/import_preview.html",
        job=job,
        form=form,
        rows=rows,
        headers=imports.HEADERS[job.kind],
        error=error,
        stale=status == 409,
    ), status


@bp.get("/import/<int:job_id>/summary.csv")
@role_required("academic_admin")
@object_required(imports.job_scope)
def import_summary(job_id):
    content = imports.result_csv(job_id)
    return Response(
        content,
        mimetype="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="sms-import-{job_id}-summary.csv"'
        },
    )


@bp.route("/parent-links/<int:link_id>/review", methods=["GET", "POST"])
@role_required("academic_admin")
@object_required(service.pending_link_scope)
def review_imported_link(link_id):
    link, guardian, student = service.read_link(link_id)
    form = ImportedLinkReviewForm(data={"expected_version": link.version})
    error, status = None, 200
    if form.validate_on_submit():
        try:
            version = service.review_imported_link(
                link_id,
                form.expected_version.data,
                form.verification_reference.data,
                form.verified.data,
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
        title=f"Verify {guardian.guardian_code} → {student.student_code}",
        resource=None,
        row=None,
        error=error,
    ), status
