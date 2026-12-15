"""Shared blueprint instance, template filters, and helpers for academic admin."""

from datetime import date, timedelta
from zoneinfo import ZoneInfo

from flask import Blueprint, request
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from werkzeug.exceptions import BadRequest, HTTPException
from wtforms.fields.choices import SelectChoice

from app.services import academic_service as service
from app.services import pdf_service as pdf

bp = Blueprint("admin_academic", __name__, url_prefix="/admin/academic")


@bp.app_template_filter("report_decimal")
def report_decimal(value):
    return pdf.display(value)


@bp.app_template_filter("last_included_date")
def last_included_date(end_exclusive):
    return end_exclusive - timedelta(days=1)


@bp.app_template_filter("import_last_date")
def import_last_date(value):
    return date.fromisoformat(value) - timedelta(days=1)


@bp.app_template_filter("import_local_time")
def import_local_time(value):
    return (
        value.astimezone(ZoneInfo("Asia/Phnom_Penh")).strftime("%Y-%m-%d %H:%M")
        + " (Phnom Penh)"
    )


def page_number():
    try:
        page = int(request.args.get("page", "1"))
        if not 1 <= page <= 100000:
            raise ValueError()
        return page
    except ValueError:
        raise BadRequest("Invalid page number.") from None


def fill_choices(form, data=None):
    data = service.choice_data() if data is None else data
    for key, values in data.items():
        if key in form:
            form[key].choices = [SelectChoice(v, label) for v, label in values]


def failure(exc):
    if isinstance(exc, HTTPException):
        if exc.code not in {400, 404, 409, 422}:
            raise exc
        return exc.description, exc.code
    return (
        "The change conflicts with existing data or historical records. Review the current details and try again.",
        409,
    )


ERRORS = (HTTPException, IntegrityError, DataError, StaleDataError)
