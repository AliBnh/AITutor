"""Measure exact evidence regression and withheld free-form coverage separately."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/phase2"))

from grading_rules import grade
from grading_named_results import named_rubric
from grading_writing import resolve_spec
from compile_curated import BASE, compile_catalog
from review_reference_rubrics import review_reference_rubrics


def rubric(exercise, reviews):
    return [
        {**criterion, "scoring_guidance": review["expected_evidence"],
         "sympy_validation_rule": json.dumps(review["rule"]) if "rule" in review else None}
        for criterion, review in zip(exercise["criteria"], reviews, strict=True)
    ]


def steps(lines):
    return [{"line_number": number, "working_latex": line} for number, line in enumerate(lines, 1)]


def exact_cases(criterion, reference):
    literal = reference if isinstance(reference, str) else json.dumps(reference, ensure_ascii=False)
    number = criterion["step_number"]
    line = f"Critère {number}: {literal}"
    return (
        ([line], "EQUIVALENT"),
        ([f"CRITERE {number}: ${literal}$"], "EQUIVALENT"),
        ([literal], "INCONCLUSIVE"),
        ([line, f"Critère {number}: valeur non vérifiable"], "INCONCLUSIVE"),
        ([f"Critère {number}: [invalide]"], "INCONCLUSIVE"),
    )


def measure():
    reviews, _ = review_reference_rubrics()
    held_out = json.loads((BASE / "reference_cases.json").read_text(encoding="utf-8-sig"))
    chapters = defaultdict(Counter)
    errors = []
    unresolved = []
    for chapter in compile_catalog():
        metrics = chapters[chapter["chapter"]]
        for exercise in chapter["exercises"]:
            identifier = exercise["record_id"]
            review = reviews[identifier]
            criteria = rubric(exercise, review)
            context = {"import_key": "curated-" + identifier, "exercise_version": 1,
                       "rubric_version": "draft-v0", "statement_latex": exercise["statement"]}
            if exercise["evaluation_only"]:
                for variant, working, marks in held_out[identifier]:
                    results = grade(criteria, steps(working.splitlines()), context)
                    metrics["held_out_free_form"] += 1
                    if all(result["outcome"] != "INCONCLUSIVE" for result in results):
                        metrics["held_out_finalized"] += 1
                        if variant == "provisional":
                            errors.append({"exercise": identifier, "variant": variant,
                                           "expected": "PROVISIONAL", "observed": "FINALIZED"})
                        elif [result["score"] for result in results] != marks:
                            errors.append({"exercise": identifier, "variant": variant,
                                           "expected": marks, "observed": [result["score"] for result in results]})
                    else:
                        if variant == "provisional":
                            metrics["held_out_expected_abstentions"] += 1
                        else:
                            metrics["held_out_unresolved"] += 1
                            missing = []
                            for result, expected in zip(results, marks, strict=True):
                                number = result["step_number"]
                                if result["outcome"] == "INCONCLUSIVE":
                                    missing.append(number)
                                elif result["score"] != expected:
                                    errors.append({"exercise": identifier, "variant": variant,
                                                   "criterion": number, "expected": expected,
                                                   "observed": result["score"]})
                            unresolved.append({"exercise": identifier, "variant": variant,
                                               "inconclusive_criteria": missing})
                continue
            metrics["published_rubric_criteria"] += len(criteria)
            if named_rubric(context, criteria) or resolve_spec(context, criteria):
                metrics["published_named_response_exercises"] += 1
            for criterion, expected in zip(criteria, review, strict=True):
                if expected["applicability"] != "SYMBOLIC":
                    metrics["narrative_criteria"] += 1
                    continue
                metrics["exact_criteria"] += 1
                for lines, verdict in exact_cases(criterion, expected["reference"]):
                    result = grade([criterion], steps(lines))[0]
                    metrics["exact_variants"] += 1
                    points = criterion["allocated_points"] if verdict == "EQUIVALENT" else 0
                    if result["outcome"] != verdict or result["score"] != points:
                        errors.append({"exercise": identifier, "criterion": criterion["step_number"],
                                       "expected": verdict, "observed": result["outcome"]})
    totals = sum(chapters.values(), Counter())
    return {
        "chapters": dict(sorted(chapters.items())), "totals": totals,
        "held_out_scope": "Original source-checked examples; free-form coverage, not exact-rule development fixtures",
        "exact_scope": "Published rubric reference and adversarial format regression; not free-form score accuracy",
        "errors": errors,
        "unresolved_responses": unresolved,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-free-form", action="store_true",
                        help="Require matching scores or the expected abstention for held-out cases")
    options = parser.parse_args()
    report = measure()
    print(json.dumps(report, ensure_ascii=True, indent=2, default=float))
    coverage_gap = report["totals"].get("held_out_unresolved", 0)
    raise SystemExit(1 if report["errors"] or (options.require_free_form and coverage_gap) else 0)
