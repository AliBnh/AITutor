from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "audit"))
from compile_curated import BASE, compile_catalog
from typed_math_rules import verify_rule


def test_curated_rule_references_and_wrong_values():
    rules = json.loads((BASE / "typed_rules.json").read_text(encoding="utf-8-sig"))
    catalog = {e["record_id"]: e for c in compile_catalog() for e in c["exercises"]}
    for exercise, criteria in rules.items():
        available = {c["step_number"] for c in catalog[exercise]["criteria"]}
        for criterion, spec in criteria.items():
            assert int(criterion) in available
            assert verify_rule(spec["rule"], spec["reference"]) == "PASS"
            reference = spec["reference"]
            if isinstance(reference, dict):
                wrong = {"lower": "999", "upper": "1000",
                         "left_closed": True, "right_closed": False}
            else:
                wrong = "999" if isinstance(reference, str) else ["999"]
            assert verify_rule(spec["rule"], wrong) == "FAIL"
            assert verify_rule(spec["rule"], None) == "INCONCLUSIVE"


def test_unknown_rule_and_malformed_expression_are_inconclusive():
    assert verify_rule({"operation": "unknown"}, "1") == "INCONCLUSIVE"
    assert verify_rule({"operation": "rational", "expected": "1"}, "1+0") == "INCONCLUSIVE"
    assert verify_rule({"operation": "polynomial", "coefficients": ["1"]}, []) == "INCONCLUSIVE"
