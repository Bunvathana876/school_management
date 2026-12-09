"""Pure domain-rule spike; policies are illustrative until school approval.

No database, authentication, authorization, or official policy is implemented.
Callers must filter eligibility/held sessions, validate permissions and transact.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date, time, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from typing import Iterable, Mapping, Sequence

Number = Decimal | int | str


def decimal_value(value: Number) -> Decimal:
    """Reject binary floats, booleans and non-finite values at the boundary."""
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, str)):
        raise ValueError('Use Decimal, an integer, or a decimal string')
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError('Invalid decimal value') from exc
    if not result.is_finite():
        raise ValueError('Decimal value must be finite')
    return result


def _percentage(value: Number) -> Decimal:
    val = decimal_value(value)
    if not Decimal(0) <= val <= Decimal(100):
        raise ValueError('Percentage must be between 0 and 100')
    return val


def intervals_overlap(start_a: time, end_a: time, start_b: time, end_b: time) -> bool:
    """Half-open same-day local time intervals. Adjacent slots do not overlap."""
    if any(t.tzinfo is not None for t in (start_a, end_a, start_b, end_b)):
        raise ValueError('Use naive local wall-clock times')
    if start_a >= end_a or start_b >= end_b:
        raise ValueError('Slot start must precede end')
    return start_a < end_b and start_b < end_a


def shared_weekday(start_a: date, end_a: date, start_b: date, end_b: date, weekday: int) -> bool:
    """True if both half-open effective ranges contain a matching weekday."""
    if isinstance(weekday, bool) or not isinstance(weekday, int) or not 0 <= weekday <= 6:
        raise ValueError('Weekday must be 0 (Monday) to 6 (Sunday)')
    if start_a >= end_a or start_b >= end_b:
        raise ValueError('Effective start must precede exclusive end')
    start, end = max(start_a, start_b), min(end_a, end_b)
    if start >= end:
        return False
    return (end - start).days > (weekday - start.weekday()) % 7


@dataclass(frozen=True)
class Slot:
    teacher: str
    room: str
    section: str
    weekday: int
    start_time: time
    end_time: time
    effective_start: date
    effective_end: date

    def __post_init__(self) -> None:
        if not all(isinstance(x, str) and x.strip() for x in (self.teacher, self.room, self.section)):
            raise ValueError('Teacher, room and section are required')
        intervals_overlap(self.start_time, self.end_time, self.start_time, self.end_time)
        shared_weekday(self.effective_start, self.effective_end,
                       self.effective_start, self.effective_end, self.weekday)


def slot_conflicts(a: Slot, b: Slot) -> tuple[str, ...]:
    """Resource conflicts regardless of term ID. Persistence must recheck under DB locks."""
    if a.weekday != b.weekday:
        return ()
    if not intervals_overlap(a.start_time, a.end_time, b.start_time, b.end_time):
        return ()
    if not shared_weekday(a.effective_start, a.effective_end, b.effective_start, b.effective_end, a.weekday):
        return ()
    return tuple(field for field in ('teacher', 'room', 'section')
                 if getattr(a, field) == getattr(b, field))


@dataclass(frozen=True)
class AttendanceSummary:
    present: int
    late: int
    absent: int
    excused: int
    denominator: int
    rate: Decimal | None


def attendance_summary(finalized_marks: Iterable[str], *, exclude_excused: bool = False) -> AttendanceSummary:
    """Caller must provide eligible finalized held-session marks only (no drafts/cancellations)."""
    counts = dict.fromkeys(('present', 'late', 'absent', 'excused'), 0)
    for mark in finalized_marks:
        if mark not in counts:
            raise ValueError('Only finalized held-session marks are accepted')
        counts[mark] += 1
    denominator = sum(counts.values()) - (counts['excused'] if exclude_excused else 0)
    with localcontext() as ctx:
        ctx.prec = 40
        rate = (Decimal(counts['present'] + counts['late']) * 100 / denominator) if denominator else None
    return AttendanceSummary(**counts, denominator=denominator, rate=rate)


@dataclass(frozen=True)
class AssessmentMark:
    score: Number | None
    maximum: Number
    weight: Number
    state: str = 'recorded'


def subject_average(marks: Sequence[AssessmentMark]) -> Decimal:
    """Normalize each recorded mark to a percentage; unresolved states block result."""
    if not marks:
        raise ValueError('At least one assessment is required')
    total = Decimal(0)
    weights = Decimal(0)
    with localcontext() as ctx:
        ctx.prec = 40
        for mark in marks:
            if mark.state != 'recorded' or mark.score is None:
                raise ValueError('Unresolved score blocks calculation')
            score, maximum, weight = map(decimal_value, (mark.score, mark.maximum, mark.weight))
            if maximum <= 0 or not Decimal(0) <= score <= maximum:
                raise ValueError('Score or maximum outside valid range')
            if not Decimal(0) < weight <= Decimal(100):
                raise ValueError('Assessment weight must be positive and at most 100')
            weights += weight
            total += score / maximum * weight
        if weights != Decimal(100):
            raise ValueError('Assessment weights must sum to exactly 100')
    return total


def term_average(subjects: Sequence[tuple[Number, Number]]) -> Decimal:
    """(subject percentage, positive coefficient) pairs; caller ensures required subjects complete."""
    if not subjects:
        raise ValueError('At least one subject is required')
    numerator, denominator = Decimal(0), Decimal(0)
    with localcontext() as ctx:
        ctx.prec = 40
        for percentage, coeff in subjects:
            p, c = _percentage(percentage), decimal_value(coeff)
            if c <= 0:
                raise ValueError('Coefficient must be positive')
            numerator += p * c
            denominator += c
        return numerator / denominator


def round_average(value: Number) -> Decimal:
    """Proposed two-decimal HALF_UP publication rule; verify with school."""
    with localcontext() as ctx:
        ctx.prec = 40
        return _percentage(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def letter_grade(value: Number, thresholds: Sequence[tuple[str, Number]]) -> str:
    """Caller supplies descending, versioned thresholds including a zero floor."""
    value = round_average(value)
    if not thresholds:
        raise ValueError('Threshold policy required')
    converted = [(name, _percentage(floor)) for name, floor in thresholds]
    if any(not isinstance(name, str) or not name.strip() for name, _ in converted):
        raise ValueError('Grade names required')
    if len({name for name, _ in converted}) != len(converted):
        raise ValueError('Grade names must be unique')
    if converted[-1][1] != 0 or any(a[1] <= b[1] for a, b in zip(converted, converted[1:])):
        raise ValueError('Thresholds must descend strictly to zero')
    return next(name for name, floor in converted if value >= floor)


def competition_ranks(averages: Mapping[str, Number | None]) -> dict[str, int | None]:
    """Proposed tie rule 1,2,2,4, on rounded published values; incomplete is unranked."""
    result: dict[str, int | None] = dict.fromkeys(averages, None)
    eligible = sorted(((key, round_average(val)) for key, val in averages.items() if val is not None),
                      key=lambda item: (-item[1], item[0]))
    previous: Decimal | None = None
    rank = 0
    for position, (key, val) in enumerate(eligible, start=1):
        if val != previous:
            rank = position
        result[key] = rank
        previous = val
    return result
