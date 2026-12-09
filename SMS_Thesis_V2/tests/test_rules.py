from dataclasses import replace
from datetime import date, time
from decimal import Decimal

import pytest

from app.services.rules import (
    AssessmentMark, Slot, attendance_summary, competition_ranks, decimal_value,
    intervals_overlap, letter_grade, round_average, shared_weekday, slot_conflicts,
    subject_average, term_average,
)

# Illustrative thresholds from the original playbook; not a verified MoEYS policy.
DEMO = [('A', 90), ('B', 80), ('C', 70), ('D', 60), ('E', 50), ('F', 0)]
SLOT = Slot('T1', 'R1', '8A', 0, time(8), time(9), date(2026, 11, 1), date(2027, 4, 1))

@pytest.mark.parametrize('start,end,expected', [
    (time(8,30), time(9,30), True), (time(9),time(10),False),
    (time(7),time(8),False), (time(7,59),time(8,1),True),
    (time(8),time(9),True),
])
def test_interval(start, end, expected):
    assert intervals_overlap(time(8), time(9), start, end) is expected

@pytest.mark.parametrize('start,end', [(time(9),time(9)),(time(10),time(9))])
def test_invalid_interval(start,end):
    with pytest.raises(ValueError):
        intervals_overlap(time(8),time(9),start,end)

@pytest.mark.parametrize('changes,expected', [
    ({'room':'R2','section':'8B'},('teacher',)),
    ({'teacher':'T2','section':'8B'},('room',)),
    ({'teacher':'T2','room':'R2'},('section',)),
    ({},('teacher','room','section')),
    ({'weekday':1},()),
    ({'start_time':time(9),'end_time':time(10)},()),
    ({'effective_start':date(2027,4,1),'effective_end':date(2027,5,1)},()),
    ({'effective_start':date(2026,11,3),'effective_end':date(2026,11,5)},()),
    ({'teacher':'T2','room':'R2','section':'8B'},()),
])
def test_slot_conflicts(changes,expected):
    assert slot_conflicts(SLOT,replace(SLOT,**changes)) == expected


def test_shared_weekday_at_boundary():
    assert shared_weekday(date(2026,11,2),date(2026,11,3),date(2026,11,2),date(2026,11,3),0)
    assert not shared_weekday(date(2026,11,3),date(2026,11,9),date(2026,11,3),date(2026,11,9),0)


def test_invalid_dates():
    with pytest.raises(ValueError):
        replace(SLOT,effective_end=SLOT.effective_start)


def test_invalid_weekday():
    with pytest.raises(ValueError):
        replace(SLOT,weekday=7)


def test_attendance_count_and_rate():
    a=attendance_summary(['present']*8+['late','absent'])
    assert (a.present,a.late,a.absent,a.denominator,a.rate)==(8,1,1,10,Decimal(90))

@pytest.mark.parametrize('exclude,expected,denom', [(False,Decimal(50),2),(True,Decimal(100),1)])
def test_excused_policy(exclude,expected,denom):
    a=attendance_summary(['present','excused'],exclude_excused=exclude)
    assert a.rate==expected and a.denominator==denom

@pytest.mark.parametrize('marks,exclude', [([],False),(['excused'],True)])
def test_no_denominator(marks,exclude):
    assert attendance_summary(marks,exclude_excused=exclude).rate is None

@pytest.mark.parametrize('status',['unmarked','draft','cancelled','unknown'])
def test_attendance_reject_unfinalized(status):
    with pytest.raises(ValueError):
        attendance_summary([status])


def test_normalized_subject_and_coefficients():
    math=subject_average([AssessmentMark(18,20,20),AssessmentMark(64,80,80)])
    assert math==Decimal(82)
    result=term_average([(math,3),(76,2),(90,1)])
    assert round_average(result)==Decimal('81.33')
    assert letter_grade(result,DEMO)=='B'


def test_zero_is_valid():
    assert subject_average([AssessmentMark(0,20,100)])==Decimal(0)

@pytest.mark.parametrize('marks', [
    [], [AssessmentMark(None,20,100,'missing')], [AssessmentMark(None,20,100,'absent')],
    [AssessmentMark(None,20,100,'exempt')], [AssessmentMark(None,20,100)],
    [AssessmentMark(21,20,100)], [AssessmentMark(-1,20,100)], [AssessmentMark(0,0,100)],
    [AssessmentMark(18,20,99)], [AssessmentMark(18,20,0)],
    [AssessmentMark(18,20,101)], [AssessmentMark('NaN',20,100)],
    [AssessmentMark(1.5,20,100)],
])
def test_bad_assessments(marks):
    with pytest.raises(ValueError):
        subject_average(marks)

@pytest.mark.parametrize('subjects',[[],[(101,1)],[(50,0)],[(50,-1)],[(50,'Infinity')]])
def test_invalid_subjects(subjects):
    with pytest.raises(ValueError):
        term_average(subjects)

@pytest.mark.parametrize('val,expected', [('89.994','B'),('89.995','A'),(90,'A'),(80,'B'),(50,'E'),('49.99','F'),(0,'F'),(100,'A')])
def test_grade_boundaries(val,expected):
    assert letter_grade(val,DEMO)==expected

@pytest.mark.parametrize('thresholds',[[],[('A',90),('B',95),('F',0)],[('A',90),('A',0)],[('A',90),('F',1)],[('A',90),('B',90),('F',0)]])
def test_invalid_thresholds(thresholds):
    with pytest.raises(ValueError):
        letter_grade(50,thresholds)


def test_ranks_ties_incomplete():
    assert competition_ranks({'A':90,'B':'79.999','C':80,'D':70,'E':None})=={'A':1,'B':2,'C':2,'D':4,'E':None}

@pytest.mark.parametrize('invalid',[True,1.2,'NaN','Infinity','not a number'])
def test_nondecimal(invalid):
    with pytest.raises(ValueError):
        decimal_value(invalid)
