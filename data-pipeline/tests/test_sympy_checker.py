"""Known equivalent/non-equivalent expression pairs + parseability checks."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "audit"))

import pytest
import sympy
from sympy.parsing.latex import parse_latex

from sympy_checker import try_parse, check_exercise, classify_exercise, check_collection


EQUIVALENT_PAIRS = [
    (r"\frac{1}{2}", r"0.5"),
    (r"x^{2}", r"x \cdot x"),
    (r"(x+1)^{2}", r"x^{2} + 2x + 1"),
    (r"\frac{x^{2}-1}{x-1}", r"x + 1"),  # formal simplification
    (r"\sqrt{4}", r"2"),
    (r"\pi", r"\pi"),
]

NON_EQUIVALENT_PAIRS = [
    (r"x^{2}", r"x^{3}"),
    (r"\frac{1}{2}", r"\frac{1}{3}"),
    (r"(x+1)^{2}", r"x^{2} + 1"),
    (r"\sqrt{9}", r"2"),
    (r"2x", r"x^{2}"),
]


@pytest.mark.parametrize("a,b", EQUIVALENT_PAIRS)
def test_expressions_equivalent(a, b):
    ea, eb = parse_latex(a), parse_latex(b)
    assert sympy.simplify(ea - eb) == 0, f"{a} != {b} symbolically"


@pytest.mark.parametrize("a,b", NON_EQUIVALENT_PAIRS)
def test_expressions_not_equivalent(a, b):
    ea, eb = parse_latex(a), parse_latex(b)
    assert sympy.simplify(ea - eb) != 0, f"{a} == {b} symbolically (should differ)"


@pytest.mark.parametrize("latex,expected", [
    (r"\frac{1}{2}", "PARSEABLE"),
    (r"x^{2}+2x+1", "PARSEABLE"),
    (r"\sqrt{x^{2}+1}", "PARSEABLE"),
    (r"P(x) = ax^{2} + bx + c", "PARSEABLE"),
    (r"@@@@ not latex @@@@", "PARSE_ERROR"),
    ("", "INCONCLUSIVE"),
])
def test_try_parse_outcomes(latex, expected):
    r = try_parse(latex)
    assert r["outcome"] == expected, f"{latex!r}: {r}"


def test_geometry_is_narrative():
    ex = {"statement_latex": "Montrer que le triangle ABC est rectangle en A. "
             "Le cercle de centre O a pour rayon 5."}
    assert classify_exercise(ex) == "NARRATIVE"


def test_algebra_is_symbolic():
    ex = {"statement_latex": "Résoudre dans ℝ : $x^{2} - 5x + 6 = 0$",
          "solution_latex": "On calcule le discriminant $\\Delta = 25 - 24 = 1$"}
    assert classify_exercise(ex) == "SYMBOLIC"


def test_check_exercise_parses_solution():
    ex = {"record_id": "ex-test-1",
          "statement_latex": "Résoudre : $x + 1 = 2$",
          "solution_latex": "On a $x = 1$"}
    r = check_exercise(ex)
    assert r["applicability"] == "SYMBOLIC"
    assert r["sympy_parseable"] is True
    assert r["parse_rate"] == 100.0


def test_check_exercise_no_math_inconclusive():
    ex = {"record_id": "ex-test-2",
          "statement_latex": "Résoudre l'équation suivante",
          "solution_latex": "On applique la méthode habituelle."}
    r = check_exercise(ex)
    assert r["applicability"] == "SYMBOLIC"
    assert r["outcome"] == "INCONCLUSIVE"


def test_collection_gate():
    exs = [
        {"record_id": f"ex-{i}", "chapter_ids": [7],
         "statement_latex": "Résoudre $x + 1 = 2$",
         "solution_latex": f"$x = {i + 1}$"}
        for i in range(10)
    ]
    r = check_collection(exs)
    assert r["gate_pass"] is True
    assert r["per_chapter"][7]["rate_pct"] == 100.0


def test_zero_parseable_available_solutions_fails_gate():
    report = check_collection([{
        "chapter_ids": [7], "statement_latex": "Résoudre x + 1 = 2",
        "solution_latex": "On applique la méthode habituelle.",
    }])
    assert report["per_chapter"][7]["gate"] == "FAIL"
    assert report["gate_pass"] is False
    assert check_collection([])["gate_pass"] is False


def test_chained_inequality_preserves_every_link():
    from sympy_checker import parse_math
    value = parse_math("0<(x-1)^2<1")
    assert len(value.args) == 2
    assert try_parse("0<<x<1")["outcome"] == "PARSE_ERROR"


def test_coordinate_tuple_does_not_drop_the_second_coordinate():
    from sympy import Eq, Tuple
    from sympy_checker import parse_math
    value = parse_math("(x,y)=(1,-2)")
    assert isinstance(value, Eq) and value.rhs == Tuple(1, -2)
    assert parse_math("(1/2,-3)") == Tuple(parse_latex("1/2"), -3)
