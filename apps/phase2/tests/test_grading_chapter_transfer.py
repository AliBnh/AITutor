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
def source_rubrics():
    reviewed, _ = review_reference_rubrics()
    return {
        exercise["record_id"]: rubric(exercise, reviewed[exercise["record_id"]])
        for chapter in compile_catalog() for exercise in chapter["exercises"]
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
    assert sum(row["path"] == "verified_certificate" for row in rows) == 9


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
