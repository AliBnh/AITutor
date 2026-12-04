"""List remaining symbolic parsing failures by original source and locus."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from sympy_checker import check_exercise


def failure_queue(exercises):
    grouped = defaultdict(list)
    for exercise in exercises:
        if not exercise.get("solution_latex") or exercise.get("needs_solution"):
            continue
        result = check_exercise(exercise)
        if result["sympy_parseable"] is not False:
            continue
        solution = exercise["solution_latex"]
        locator = exercise.get("locator", {})
        if any("\ue000" <= character <= "\uf8ff" for character in solution):
            reason = "PDF_GLYPH_RECOVERY"
        elif not result.get("blocks_checked"):
            reason = "MISSING_STRUCTURED_MATH"
        else:
            reason = "FORMULA_PARSE_FAILURE"
        key = (exercise.get("source_url"), exercise.get("source_sha256"),
               tuple(exercise.get("chapter_ids", [])), reason)
        grouped[key].append({
            "record_id": exercise["record_id"], "locator": locator,
            "parsed_blocks": result.get("parseable"), "total_blocks": result.get("blocks_checked"),
        })
    output = [
        {"source_url": url, "source_sha256": digest, "chapters": list(chapters),
         "reason": reason, "count": len(records),
         "records": sorted(records, key=lambda record: record["record_id"])}
        for (url, digest, chapters, reason), records in grouped.items()
    ]
    return sorted(output, key=lambda row: (-row["count"], row["source_url"] or "",
                                           row["reason"], row["source_sha256"] or ""))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("exercises", type=Path)
    cli.add_argument("--summary", action="store_true")
    args = cli.parse_args()
    exercises = [json.loads(line) for line in args.exercises.read_text(encoding="utf-8").splitlines()
                 if line.strip()]
    report = failure_queue(exercises)
    if args.summary:
        report = [{key: value for key, value in row.items() if key != "records"} for row in report]
    print(json.dumps(report, ensure_ascii=True, indent=2))
