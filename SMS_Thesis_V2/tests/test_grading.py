"""Stage 8A grading contract. Letter bands are demo rules, not official policy."""

from decimal import Decimal

import pytest

from app.services.grading_service import calculate_k12, calculate_short_course
from app.services.rules import AssessmentMark, competition_ranks

DEMO_BANDS = list(zip("ABCDEF", (90, 80, 70, 60, 50, 0), strict=True))


def test_k12_normalization_and_coefficient_weights():
    subjects = [
        ([AssessmentMark("18", "20", "20"), AssessmentMark("64", "80", "80")], 3),
        ([AssessmentMark("76", "100", "100")], 2),
        ([AssessmentMark("90", "100", "100")], 1),
    ]
    assert calculate_k12(subjects, DEMO_BANDS, 50) == {
        "average": Decimal("81.33"),
        "letter": "B",
        "passed": True,
        "subjects": [Decimal(82), Decimal(76), Decimal(90)],
    }


@pytest.mark.parametrize(
    "score, letter",
    [
        ("100", "A"),
        ("90", "A"),
        ("89.994", "B"),
        ("89.995", "A"),
        ("80", "B"),
        ("79.99", "C"),
        ("70", "C"),
        ("69.99", "D"),
        ("60", "D"),
        ("59.99", "E"),
        ("50", "E"),
        ("49.99", "F"),
        ("0", "F"),
    ],
)
def test_demo_letter_bands_at_thresholds(score, letter):
    grade = calculate_k12([([AssessmentMark(score, 100, 100)], 1)], DEMO_BANDS, 50)
    assert grade["letter"] == letter
    assert grade["passed"] == (letter != "F")


def test_competition_rank_ties_use_published_precision():
    averages = {
        "top": "90",
        "tie_1": "80",
        "tie_2": "79.999",
        "next": "76",
        "pending": None,
    }
    assert competition_ranks(averages) == {
        "top": 1,
        "tie_1": 2,
        "tie_2": 2,
        "next": 4,
        "pending": None,
    }


@pytest.mark.parametrize(
    "exam, percentage, passed",
    [("20", "50.00", True), ("19.99", "49.98", False), ("40", "100.00", True)],
)
def test_short_course_weighted_percentage_and_pass_boundary(exam, percentage, passed):
    result = calculate_short_course(
        [AssessmentMark(exam, 40, 80), AssessmentMark(exam, 40, 20)], 50
    )
    assert result == {"percentage": Decimal(percentage), "passed": passed}


def test_short_course_normalizes_distinct_module_maxima():
    assert calculate_short_course(
        [AssessmentMark(18, 20, 30), AssessmentMark(32, 40, 70)], 80
    ) == {"percentage": Decimal("83.00"), "passed": True}
