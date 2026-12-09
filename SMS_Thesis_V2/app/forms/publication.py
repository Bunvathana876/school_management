"""Explicit review of a complete publication and bounded homeroom remarks."""

from flask_wtf import FlaskForm
from wtforms import FieldList, Form, FormField, HiddenField, TextAreaField
from wtforms.validators import InputRequired, Length, Optional, Regexp

from app.forms.grading import identifier


class RemarkForm(Form):
    student_id = identifier("Student")
    remark = TextAreaField("Homeroom remarks", validators=[Optional(), Length(max=500)])


class PublicationForm(FlaskForm):
    source_digest = HiddenField(validators=[InputRequired(), Regexp(r"^[a-f0-9]{64}$")])
    reason = TextAreaField(
        "Publication review reason",
        validators=[InputRequired(), Length(min=10, max=500)],
    )
    remarks = FieldList(FormField(RemarkForm), max_entries=500)
