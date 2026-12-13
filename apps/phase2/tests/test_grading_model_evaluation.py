from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from phase4_model_evaluation import compare, prompt


def test_experiment_label_and_finalization_metrics_are_independent():
    exercise = {"statement": "Calculer x.", "worked_solution": "x=2",
                "criteria": [{"allocated_points": 1}]}
    cases = [("correct", "x=2", [1]), ("provisional", "Énoncé incomplet", [0])]
    report, differences = compare(exercise, cases, [
        {"marks": [1], "provisional": False},
        {"marks": [0], "provisional": False},
    ])
    assert report == {"evaluated": 2, "exact_marks": 1, "unsafe_finalization": 1}
    assert differences[0]["variant"] == "provisional"
    review = [{"expected_evidence": "Valeur de x", "reference": "2"}]
    sent = prompt(exercise, review, cases)["messages"][1]["content"]
    assert '"correct"' not in sent and '"provisional"' not in sent


def test_experiment_refuses_provider_marks_outside_the_rubric():
    with pytest.raises(ValueError, match="grade shape"):
        compare({"criteria": [{"allocated_points": 1}]}, [("correct", "x=2", [1])],
                [{"marks": [2], "provisional": False}])
