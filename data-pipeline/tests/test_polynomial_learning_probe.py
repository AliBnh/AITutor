from fractions import Fraction
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "audit"))
from polynomial_learning_probe import PolynomialAttempt


CORRECT = ["c=5", "a+b=0", "4a-2b=-2", "a=-1/3", "b=1/3"]
ALTERNATIVE = ["P=5+t*x*(x-1)", "P(-2)=5+6t=3", "t=-1/3"]


@pytest.mark.parametrize("working", [CORRECT, ALTERNATIVE])
def test_correct_methods_after_three_hints(working):
    attempt = PolynomialAttempt(Fraction(1, 2))
    hints = [attempt.next_hint() for _ in range(3)]
    assert len(set(hints)) == 3
    assert attempt.next_hint() is None
    grade = attempt.submit(working)
    assert grade["status"] == "FINAL"
    assert [step["points"] for step in grade["criteria"]] == [1, 1, 2]
    assert all(step["lines"] for step in grade["criteria"])
    assert attempt.mastery == Fraction(13, 20)
    assert attempt.submit(working) == grade
    assert attempt.attempts == 1 and attempt.mastery == Fraction(13, 20)


def test_partial_and_provisional_revision():
    attempt = PolynomialAttempt()
    grade = attempt.submit(["c=5", "a=[illisible]"])
    assert grade["status"] == "PROVISIONAL" and grade["total"] is None
    assert attempt.mastery == 0
    grade = attempt.submit(["c=5"])
    assert grade["status"] == "FINAL" and grade["total"] == 1
    assert attempt.attempts == 1 and attempt.mastery == Fraction(3, 40)


def test_surrender_never_grades_or_updates_mastery():
    attempt = PolynomialAttempt()
    attempt.surrender()
    assert attempt.next_hint() is None
    with pytest.raises(ValueError, match="Surrendered"):
        attempt.submit(CORRECT)
    assert attempt.mastery == 0 and attempt.final is None
