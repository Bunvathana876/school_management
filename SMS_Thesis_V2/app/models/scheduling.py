"""Recurring timetable definitions; weekday zero is Monday."""

from app.extensions import db
from app.models.base import Identity, Mutable, choices, date_interval, fk


class TimetableSlot(Identity, Mutable, db.Model):
    __tablename__ = "timetable_slots"
    teaching_assignment_id = fk("teaching_assignments.id")
    replaces_slot_id = fk("timetable_slots.id", nullable=True, unique=True)
    classroom_id = fk("classrooms.id")
    weekday = db.Column(db.SmallInteger, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_exclusive = db.Column(db.Date, nullable=False)
    status = db.Column(
        db.String(16), nullable=False, default="active", server_default="active"
    )
    __table_args__ = (
        date_interval(),
        choices("status", ("active", "retired")),
        db.CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        db.CheckConstraint("start_time < end_time", name="positive_time_interval"),
    )
