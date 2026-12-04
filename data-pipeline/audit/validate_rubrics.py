"""Audit legacy rubrics without executing their rule strings."""
from decimal import Decimal
import json
from pathlib import Path


def main():
    path = Path(__file__).with_name("polynomial_rubrics.json")
    rubrics = json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)
    failures = []
    unverified = []
    for rubric in rubrics:
        identifier = rubric["rubric_id"]
        criteria = rubric["criteria"]
        allocated = [Decimal(step["allocated_points"]) for step in criteria]
        total = Decimal(rubric["total_points"])
        if (not allocated or not total.is_finite() or total <= 0
                or any(not points.is_finite() or points < 0 for points in allocated)
                or sum(allocated) != total):
            failures.append(f"{identifier}: invalid point allocation")
        for step in criteria:
            key = f"{identifier} step {step.get('step_number')}"
            if not step.get("description") or not step.get("scoring_guidance"):
                failures.append(f"{key}: missing description or scoring guidance")
            if step.get("applicability") == "SYMBOLIC":
                unverified.append(f"{key}: migrate the legacy rule to a typed verifier")
            elif step.get("applicability") == "NARRATIVE":
                unverified.append(f"{key}: narrative correctness needs evidence")
            else:
                failures.append(f"{key}: unknown applicability")
    for message in failures:
        print(f"FAIL {message}")
    for message in unverified:
        print(f"UNVERIFIED {message}")
    print(f"{len(rubrics)} rubrics | {len(failures)} failures | "
          f"{len(unverified)} unverified criteria")
    return int(bool(failures or unverified or not rubrics))


if __name__ == "__main__":
    raise SystemExit(main())
