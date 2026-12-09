"""Shared persistence types; no service commits or authorization in models."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import TypeDecorator
from sqlalchemy.orm import declared_attr

from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    impl = db.DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            if not isinstance(value, datetime) or value.utcoffset() is None:
                raise ValueError("Event timestamps must be timezone-aware")
            return value.astimezone(timezone.utc)
        return value

    def process_result_value(self, value, dialect):
        return value.astimezone(timezone.utc) if value is not None else None


class ExactNumeric(TypeDecorator):
    """Reject floats, nonfinite numbers and implicit rounding before SQL binding."""

    impl = db.Numeric
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, (float, bool)):
            raise ValueError("Use Decimal, an integer or a decimal string")
        try:
            number = Decimal(value)
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid decimal") from None
        if not number.is_finite():
            raise ValueError("Decimal must be finite")
        if number.as_tuple().exponent < -self.impl.scale:
            raise ValueError("Unsupported decimal precision")
        if abs(number) >= Decimal(10) ** (self.impl.precision - self.impl.scale):
            raise ValueError("Decimal out of range")
        return number


def fk(target, *, nullable=False, unique=False):
    return db.Column(
        db.BigInteger,
        db.ForeignKey(target, ondelete="RESTRICT"),
        nullable=nullable,
        unique=unique,
        index=True,
    )


def choices(column, values):
    # Identifiers and values here are static schema constants, never user input.
    return db.CheckConstraint(
        f"{column} IN ({', '.join(repr(v) for v in values)})", name=f"{column}_allowed"
    )


def date_interval():
    return db.CheckConstraint("start_date < end_exclusive", name="positive_interval")


class Identity:
    id = db.Column(db.BigInteger, db.Identity(always=True), primary_key=True)


class Mutable:
    created_at = db.Column(
        UTCDateTime(), nullable=False, default=utc_now, server_default=db.func.now()
    )
    updated_at = db.Column(
        UTCDateTime(),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=db.func.now(),
    )
    version = db.Column(db.Integer, nullable=False, default=1, server_default="1")

    @declared_attr
    def __mapper_args__(cls):
        return {"version_id_col": cls.version}


class SoftRemoval:
    is_active = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )
    deleted_at = db.Column(UTCDateTime())


def soft_removal_check():
    return db.CheckConstraint(
        "deleted_at IS NULL OR NOT is_active", name="removed_inactive"
    )
