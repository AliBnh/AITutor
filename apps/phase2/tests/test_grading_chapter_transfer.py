"""Fresh, source-derived criterion checks distinct from the free-form holdout."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from phase4_benchmark import compile_catalog, review_reference_rubrics, rubric, grade
from phase4_inventory import inventory


CASES = [
    ("N01-02", 1, "18/48 = 9/24 = 3/8", "3/7"),
    ("A02-03", 1, "4+2+5 = 11", "12"),
    ("V03-01", 1, "[6,-2]", "[-6,2]"),
    ("P04-01", 2, "[-3,0]", "[0,-3]"),
    ("O05-01", 1, "12*2 = 8*3 = 24", "20"),
    ("D06-01", 2, "[-3,0]", "[0,2]"),
    ("L07-01", 1, "2*2", "3"),
    ("E08-01", 1, "4(x-2) = 4x-8", "4x-2"),
    ("T09-01", 2, "150/180 = 15/18 = 5/6", "6/5"),
    ("T10-01", 1, "30/180 = 1/6", "1/3"),
    ("F11-01", 2, "2*(-2)^2-3 = 5", "-11"),
    ("X12-01", 2, "[-2,-2]", "[4,-6]"),
    ("P13-01", 2, "[8,-15]", "[8,15]"),
    ("G14-08", 1, "4/12 = 1/3", "3"),
    ("S15-01", 1, "5+9+6 = 20", "19"),
]


@pytest.fixture(scope="module")
def source_exercises():
    return {exercise["record_id"]: exercise for chapter in compile_catalog() for exercise in chapter["exercises"]}


@pytest.fixture(scope="module")
def source_rubrics(source_exercises):
    reviewed, _ = review_reference_rubrics()
    return {
        identifier: rubric(exercise, reviewed[identifier]) for identifier, exercise in source_exercises.items()
    }


@pytest.mark.parametrize("exercise,index,correct,incorrect", CASES)
def test_fresh_evidence_results_and_abstention(source_rubrics, exercise, index, correct, incorrect):
    criteria = [source_rubrics[exercise][index - 1]]
    outcomes = [(correct, "EQUIVALENT"), (incorrect, "NOT_EQUIVALENT"), ("valeur illisible", "INCONCLUSIVE")]
    for payload, expected in outcomes:
        result = grade(criteria, [{"line_number": 7, "working_latex": f"Critère {index}: {payload}"}])[0]
        assert (result["outcome"], result["lines"]) == (expected, [7])


@pytest.mark.parametrize("raw,expected", [
    ("1/3 = 1/2", "INCONCLUSIVE"),
    ("(2-1)/2 = 1/2", "EQUIVALENT"),
    ("(3×2−4)÷2² = 1/2", "EQUIVALENT"),
    ("1/0 = 1/2", "INCONCLUSIVE"),
    ("x/x = 1/2", "INCONCLUSIVE"),
])
def test_a_correct_final_number_cannot_hide_an_invalid_derivation(raw, expected):
    criterion = {"step_number": 1, "allocated_points": 1,
                 "sympy_validation_rule": json.dumps({"operation": "rational", "expected": "1/2"})}
    assert grade([criterion], [{"line_number": 1, "working_latex": f"Critère 1: {raw}"}])[0]["outcome"] == expected


def test_every_published_criterion_has_a_release_path_and_provenance():
    rows = inventory()
    assert len(rows) == len({(row["exercise"], row["criterion"]) for row in rows}) == 527
    assert {row["chapter"] for row in rows} == set(range(1, 16))
    assert all(row["evidence_required"].strip() and len(row["source_sha256"]) == 64 for row in rows)
    assert sum(row["path"] == "verified_certificate" for row in rows) == 10


@pytest.mark.parametrize("working,expected", [
    (r"]-\infty;-2] \cup [3;+\infty[", "EQUIVALENT"),
    ("]−∞;−2]∪[3;+∞[", "EQUIVALENT"),
    ("]-∞;-2[∪[3;+∞[", "NOT_EQUIVALENT"),
    ("[-∞;-2]∪[3;+∞[", "INCONCLUSIVE"),
    ("[3;2]", "INCONCLUSIVE"),
])
def test_interval_proof_keeps_boundary_inclusion_and_domains(working, expected):
    rule = {"operation": "interval_union", "expected": [
        {"lower": None, "upper": "-2", "left_closed": False, "right_closed": True},
        {"lower": "3", "upper": None, "left_closed": True, "right_closed": False},
    ]}
    criterion = {"step_number": 1, "allocated_points": 1, "sympy_validation_rule": json.dumps(rule)}
    actual = grade([criterion], [{"line_number": 1, "working_latex": f"Critère 1: {working}"}])[0]
    assert actual["outcome"] == expected


@pytest.mark.parametrize("working,expected,lines", [
    ("q=8, r=3; 0≤3<11", "EQUIVALENT", [1]),
    ("q=8, r=3; 0<=r<11", "EQUIVALENT", [1]),
    ("q=7, r=14; 0≤14<11", "NOT_EQUIVALENT", [1]),
    ("q=8, r=3; 0≤4<11", "INCONCLUSIVE", []),
    ("q=8, r=3; 0≤3<12", "INCONCLUSIVE", []),
    ("q=8, r=3", "INCONCLUSIVE", []),
    ("q=8, r=3; 0≤3<11\nMais je donne r=4.", "INCONCLUSIVE", []),
])
def test_unlabelled_euclidean_reasoning_requires_matching_bounds(working, expected, lines):
    rule = {"operation": "euclidean_division", "dividend": "91", "divisor": "11"}
    criterion = {"step_number": 2, "allocated_points": 1, "sympy_validation_rule": json.dumps(rule)}
    steps = [{"line_number": n, "working_latex": line} for n, line in enumerate(working.splitlines(), 1)]
    result = grade([criterion], steps)[0]
    assert (result["outcome"], result["lines"]) == (expected, lines)


@pytest.mark.parametrize("dividend,divisor", [(117, 8), (91, 11), (68, 17), (5, 7)])
def test_written_division_checks_the_correct_calculations_and_bounds(dividend, divisor):
    q, r = divmod(dividend, divisor)
    product = q * divisor
    statement = f"Diviser {dividend} par {divisor}. Donner quotient et reste et expliquer pourquoi ce reste convient."
    guidance = (f"Calculer le produit {divisor}×{q}.", f"Soustraire ce produit de {dividend}.",
                f"Donner quotient puis reste et vérifier 0≤r<{divisor}.")
    rules = [{"operation": "rational", "expected": str(value)} for value in (product, r)] + [
        {"operation": "euclidean_division", "dividend": str(dividend), "divisor": str(divisor)}]
    criteria = [{"step_number": n, "allocated_points": 1, "scoring_guidance": label,
                 "sympy_validation_rule": json.dumps(rule)}
                for n, (label, rule) in enumerate(zip(guidance, rules, strict=True), 1)]

    def outcomes(working):
        return [item["outcome"] for item in grade(criteria, [{"line_number": 1, "working_latex": working}],
                                                  {"statement_latex": statement})]

    working = f"{divisor}×{q}={product}; {dividend}−{product}={r}; 0≤{r}<{divisor}, donc q={q} et r={r}."
    assert outcomes(working) == ["EQUIVALENT"] * 3
    assert outcomes(working.replace(f"×{q}", f"×{q + 1}")) == ["INCONCLUSIVE"] * 3
    assert outcomes(working.replace(f"<{divisor}", f"<{divisor + 1}")) == ["INCONCLUSIVE"] * 3
    assert outcomes(working.replace(f"q={q}", f"q={q + 1}")) == ["EQUIVALENT", "EQUIVALENT", "NOT_EQUIVALENT"]


@pytest.mark.parametrize("exercise,answer,verified", [
    ("V03-01", ["AB=(4+2,1-3)", "BA=(−6;2)"], {1, 2}),
    ("V03-01", ["AB=(4+2,1-3)", "BA=(−6;2)", "Donc BA=−AB"], {1, 2, 3}),
    ("V03-01", ["BA=−AB", "AB=(4+2,1-3)", "BA=(−6;2)"], {1, 2}),
    ("V03-04", ["BC=(1,4)", "D=(2;4)"], {2, 3}),
    ("V03-05", ["AM=(6,−4)", "B=(8,−5)"], {1, 3}),
    ("V03-09", ["AP=(4;2)", "P=(6,1)"], {2, 3}),
    ("V03-11", ["AB=(2,1)", "C=(5,5)"], {1, 2}),
])
def test_named_coordinates_preserve_unverified_method_marks(source_exercises, source_rubrics, exercise, answer, verified):
    statement = source_exercises[exercise]["statement"]
    context = {"import_key": "curated-" + exercise, "statement_latex": statement,
               "exercise_version": 1, "rubric_version": "draft-v0"}
    steps = [{"line_number": n, "working_latex": line} for n, line in enumerate(answer, 1)]
    results = grade(source_rubrics[exercise], steps, context)
    assert {r["step_number"] for r in results if r["outcome"] == "EQUIVALENT"} == verified
    assert all(r["lines"] for r in results if r["step_number"] in verified)
    assert all(r["outcome"] == "INCONCLUSIVE" for r in results if r["step_number"] not in verified)
    assert all(r["outcome"] == "INCONCLUSIVE" for r in grade(
        source_rubrics[exercise], steps, {**context, "statement_latex": statement + " Translaté."}))
