"""Inventory Phase 4 evidence paths against the versioned public rubric catalogue."""
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase4_benchmark import compile_catalog, review_reference_rubrics, rubric
from grading_named_results import named_rubric
from grading_proofs import bound_proof
from grading_writing import resolve_spec


def inventory():
    reviews, _ = review_reference_rubrics()
    records = []
    for chapter in compile_catalog():
        for exercise in chapter["exercises"]:
            if exercise["evaluation_only"]:
                continue
            key = "curated-" + exercise["record_id"]
            criteria = rubric(exercise, reviews[exercise["record_id"]])
            context = {
                "import_key": key, "statement_latex": exercise["statement"],
                "exercise_version": 1, "rubric_version": "draft-v0",
            }
            names = named_rubric(context, criteria)
            writing = resolve_spec(context, criteria)
            proof = bound_proof(context, criteria)
            for criterion in criteria:
                index = criterion["step_number"]
                rule = json.loads(criterion["sympy_validation_rule"] or "null")
                declared_proof = proof and index in proof[1]
                if rule:
                    family = rule["operation"]
                    path = "named_exact" if any(number == index for number, _ in names.values()) or writing else "labelled_exact"
                elif declared_proof:
                    family, path = "proof_chain", "verified_certificate"
                elif writing:
                    family, path = "assertion_with_reason", "verified_statement"
                else:
                    family, path = "narrative", "provisional"
                records.append({
                    "chapter": chapter["chapter"], "exercise": key, "criterion": index,
                    "source": exercise["source_file"], "source_sha256": exercise["source_sha256"],
                    "exercise_version": 1, "rubric_version": "draft-v0",
                    "family": family, "path": path, "evidence_required": criterion["scoring_guidance"],
                })
    return records


if __name__ == "__main__":
    entries = inventory()
    print(json.dumps({"counts": Counter(item["path"] for item in entries), "criteria": entries},
                     ensure_ascii=True, indent=2))
