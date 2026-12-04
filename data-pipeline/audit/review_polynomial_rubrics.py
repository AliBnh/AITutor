"""Check exact reference evidence for all criteria in the curated polynomial bank."""
import json

from compile_curated import BASE, compile_catalog
from crosscheck_curated_answers import check_polynomials
from rule_coverage import parse_reference
from typed_math_rules import verify_rule


def audit_polynomial_rubrics():
    review = json.loads((BASE / "polynomial_rubric_review.json").read_text(encoding="utf-8"))
    chapter = next(item for item in compile_catalog() if item["chapter"] == 7)
    if review["source_sha256"] != chapter["source_sha256"]:
        raise ValueError("The polynomial source changed after rubric review")
    catalogue = {item["record_id"]: item for item in chapter["exercises"]}
    rules = review["criteria"]
    if set(catalogue) != set(rules):
        raise ValueError("Incomplete criterion inventory")
    maths = check_polynomials()
    symbolic = narrative = 0
    for identifier, exercise in catalogue.items():
        criteria = rules[identifier]
        if len(criteria) != len(exercise["criteria"]) or not maths.get(identifier):
            raise ValueError(f"Invalid exercise or criterion count: {identifier}")
        for index, criterion in enumerate(criteria, 1):
            if not criterion["expected_evidence"].strip():
                raise ValueError(f"Missing expected evidence: {identifier}/{index}")
            if criterion["applicability"] == "NARRATIVE":
                narrative += 1
                continue
            if criterion["applicability"] != "SYMBOLIC":
                raise ValueError(f"Unknown applicability: {identifier}/{index}")
            rule, ref = criterion["rule"], criterion["reference"]
            if verify_rule(rule, ref) != "PASS" or not parse_reference(ref, rule["operation"]):
                raise ValueError(f"Unverified symbolic reference: {identifier}/{index}")
            symbolic += 1
    return {"exercises": len(catalogue), "symbolic_criteria": symbolic,
            "narrative_criteria": narrative, "scope": "Chapter 7 curated reference rubrics"}


if __name__ == "__main__":
    print(json.dumps(audit_polynomial_rubrics(), indent=2))
