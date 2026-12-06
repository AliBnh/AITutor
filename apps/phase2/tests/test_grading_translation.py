import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from grading_rules import grade


@pytest.mark.parametrize("points", [
    ((0, 0), (1, 2), (7, 2)), ((-4, 3), (1, -1), (-5, -3)),
    ((4, 4), (4, 5), (-6, 0)), ((9, -10), (-12, -10), (7, -3)),
    ((8, -3), (-16, -9), (1, 0)), ((-1, -1), (3, 6), (0, -5)),
])
def test_transfer_to_unseen_translations(points):
    a, b, c = points
    delta = tuple(end - start for start, end in zip(a, b))
    d = tuple(start + movement for start, movement in zip(c, delta))
    statement = f"La translation qui envoie A={a} sur B={b} envoie C={c} sur D. Trouver D et justifier."
    expected = [delta, None, d]
    criteria = [{"step_number": step, "scoring_guidance": guidance, "allocated_points": 1,
                 "sympy_validation_rule": json.dumps({"operation": "rational_tuple", "expected": list(map(str, value))})
                 if value is not None else None}
                for step, (guidance, value) in enumerate(zip(("B moins A", "Une translation impose CD=AB.",
                                                              "C+(B−A)"), expected), 1)]

    def outcomes(working, problem=statement):
        return [r["outcome"] for r in grade(criteria, [{"line_number": 1, "working_latex": working}],
                                             {"statement_latex": problem})]

    correct = f"AB={delta}; AB=CD; D={d}"
    assert outcomes(correct) == ["EQUIVALENT"] * 3
    formula = f"T(x,y)=(x+({delta[0]}),y+({delta[1]})); déplacement constant est {delta}, égal à CD; T{c}={d}"
    assert outcomes(formula) == ["EQUIVALENT"] * 3
    assert outcomes(formula.replace(f"T{c}", "T(99,99)")) == ["INCONCLUSIVE"] * 3
    assert outcomes(formula.replace("y+(", "2y+(")) == ["INCONCLUSIVE"] * 3
    assert outcomes(f"AB={delta}; D={d}") == ["EQUIVALENT", "INCONCLUSIVE", "EQUIVALENT"]
    assert outcomes(f"AB={delta}; CD=AB; D={c}") == ["EQUIVALENT", "EQUIVALENT", "NOT_EQUIVALENT"]
    assert outcomes(correct + "; je change le signe du déplacement") == ["INCONCLUSIVE"] * 3
    assert outcomes(correct, statement.replace(f" A={a}", " A=(16,17)")) == ["INCONCLUSIVE"] * 3
