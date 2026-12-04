"""Audit the independently reviewed criteria in the curated library."""
import json

from compile_curated import BASE, compile_catalog
from crosscheck_curated_answers import answer_checks
from review_curated_inventory import review_inventory
from review_polynomial_rubrics import audit_polynomial_rubrics
from rule_coverage import parse_reference
from typed_math_rules import verify_rule


def review_reference_rubrics():
    from collections import Counter

    chapter7 = audit_polynomial_rubrics()
    reviews = json.loads((BASE / "additional_rubric_reviews.json").read_text(encoding="utf-8"))
    official7 = json.loads((BASE / "polynomial_rubric_review.json").read_text(encoding="utf-8"))
    evidence = dict(official7["criteria"])
    counts = {7: chapter7}
    reviewed = {record["record_id"]: record for record in review_inventory()}
    exact = answer_checks()
    for catalogue in compile_catalog():
        chapter = catalogue["chapter"]
        blob = reviews.get(str(chapter))
        if blob is None:
            continue
        if blob["source_sha256"] != catalogue["source_sha256"]:
            raise ValueError(f"Stale rubric evidence for chapter {chapter}")
        expected = blob["criteria"]
        if set(expected) != {problem["record_id"] for problem in catalogue["exercises"]}:
            raise ValueError(f"Incomplete exercise list for chapter {chapter}")
        subtotal = Counter()
        for problem in catalogue["exercises"]:
            identifier = problem["record_id"]
            criteria = expected[identifier]
            if (len(criteria) != len(problem["criteria"])
                    or reviewed[identifier]["answer_review_status"] == "FAIL"
                    or (identifier in exact and not exact[identifier])):
                raise ValueError(f"Invalid review for {identifier}")
            evidence[identifier] = criteria
            if not problem["evaluation_only"]:
                subtotal["library_exercises"] += 1
            for index, criterion in enumerate(criteria, 1):
                mode = criterion["applicability"]
                if not criterion["expected_evidence"].strip() or mode not in {"SYMBOLIC", "NARRATIVE"}:
                    raise ValueError(f"No explicit evidence for {identifier}/{index}")
                if mode == "SYMBOLIC":
                    rule, reference = criterion["rule"], criterion["reference"]
                    if (verify_rule(rule, reference) != "PASS"
                            or not parse_reference(reference, rule["operation"])):
                        raise ValueError(f"Symbolic rule failed for {identifier}/{index}")
                subtotal[mode.lower() + "_criteria"] += 1
        counts[chapter] = dict(subtotal)
    return evidence, counts


if __name__ == "__main__":
    _, counts = review_reference_rubrics()
    print(json.dumps(counts, indent=2))
