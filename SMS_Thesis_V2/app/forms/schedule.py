"""Validated future timetable and explicit teaching responsibility forms."""

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    IntegerField,
    SelectField,
    SubmitField,
    TimeField,
)
from wtforms.fields.choices import SelectChoice
from wtforms.validators import InputRequired, NumberRange, Optional

from app.forms.academic import reference
from app.services.schedule_service import DAYS


class AssignmentForm(FlaskForm):
    class_section_id = reference("Class section")
    subject_id = reference("Curriculum subject")
    teacher_id = reference("Teacher profile")
    first = DateField("First teaching date", validators=[InputRequired()])
    last = DateField("Last teaching date (included)", validators=[InputRequired()])
    confirmed = BooleanField(
        "I approve this teacher’s responsibility and access to the class subject during these dates.",
        validators=[InputRequired()],
    )
    submit = SubmitField("Assign teacher")


class SlotForm(FlaskForm):
    assignment_id = reference("Dated teaching assignment")
    classroom_id = reference("Classroom")
    weekday = SelectField(
        "Weekday",
        choices=[SelectChoice(i, name) for i, name in enumerate(DAYS)],
        coerce=int,
        validators=[InputRequired()],
    )
    start_time = TimeField("Lesson starts (Phnom Penh)", validators=[InputRequired()])
    end_time = TimeField("Lesson ends (Phnom Penh)", validators=[InputRequired()])
    first = DateField("Effective from / change date", validators=[InputRequired()])
    last = DateField("Last date (included)", validators=[InputRequired()])
    expected_version = IntegerField(
        "Version", validators=[Optional(), NumberRange(min=1, max=2147483647)]
    )
    check = SubmitField("Check conflicts")
    submit = SubmitField("Save timetable slot")


class EndSlotForm(FlaskForm):
    expected_version = IntegerField(
        "Version", validators=[InputRequired(), NumberRange(min=1, max=2147483647)]
    )
    effective_date = DateField(
        "First date without these lessons", validators=[InputRequired()]
    )
    confirmed = BooleanField(
        "I have reviewed the date. Earlier lessons and attendance will be preserved.",
        validators=[InputRequired()],
    )
    submit = SubmitField("End future lessons")
