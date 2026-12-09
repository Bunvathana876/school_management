"""Attendance starts unmarked; every posted roster is validated again by its service."""

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    FieldList,
    Form,
    FormField,
    IntegerField,
    RadioField,
    SelectField,
    TextAreaField,
)
from wtforms.fields.choices import SelectChoice
from wtforms.validators import InputRequired, Length, NumberRange, Optional

from app.services.attendance_service import MARKS, MAX_ROSTER


class OpenAttendanceForm(FlaskForm):
    held_confirmed = BooleanField(
        "I confirm this scheduled lesson is held, and I have checked holidays and cancellations.",
        validators=[InputRequired()],
    )


class MarkForm(Form):
    enrollment_id = IntegerField(
        validators=[InputRequired(), NumberRange(min=1, max=2**63 - 1)]
    )
    expected_version = IntegerField(
        validators=[InputRequired(), NumberRange(min=1, max=2147483647)]
    )
    status = RadioField(
        "Attendance",
        choices=[SelectChoice(s, s.title()) for s in MARKS],
        validators=[InputRequired()],
    )
    remark = TextAreaField("Optional remark", validators=[Optional(), Length(max=500)])


class AttendanceForm(FlaskForm):
    expected_version = IntegerField(
        validators=[InputRequired(), NumberRange(min=1, max=2147483647)]
    )
    marks = FieldList(FormField(MarkForm), max_entries=MAX_ROSTER)
    reviewed = BooleanField(
        "I reviewed every student's mark and confirm this roster is complete."
    )


class AttendanceCorrectionForm(FlaskForm):
    record_version = IntegerField(
        validators=[InputRequired(), NumberRange(min=1, max=2147483647)]
    )
    session_version = IntegerField(
        validators=[InputRequired(), NumberRange(min=1, max=2147483647)]
    )
    previous_correction_id = IntegerField(
        validators=[Optional(), NumberRange(min=0, max=2**63 - 1)]
    )
    status = SelectField(
        "Correct attendance to",
        choices=[SelectChoice(s, s.title()) for s in MARKS[1:]],
        validators=[InputRequired()],
    )
    remark = TextAreaField(
        "Optional corrected remark", validators=[Optional(), Length(max=500)]
    )
    reason = TextAreaField(
        "Reason for correction", validators=[InputRequired(), Length(min=10, max=500)]
    )


class ConfirmAttendanceCorrectionForm(FlaskForm):
    confirmed = BooleanField(
        "I approve this exact amendment. The original attendance record will be retained.",
        validators=[InputRequired()],
    )
